#!/usr/bin/env python3
"""
Livermore Backtester
Backtest trading strategies based on Jesse Livermore's principles.

Key Features:
- Simulate trades based on breakout/pullback signals
- Position sizing based on ATR (volatility-adjusted)
- Trailing stops and fixed stops
- Performance analytics and equity curves
- Trade journaling with entry/exit reasoning
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum
import json
import argparse
import matplotlib.pyplot as plt
from pathlib import Path


class SignalType(Enum):
    BREAKOUT = "breakout"
    PULLBACK_MA = "pullback_ma"


class ExitReason(Enum):
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"
    TRAILING_STOP = "trailing_stop"
    TIME_EXIT = "time_exit"
    SIGNAL_REVERSE = "signal_reverse"


@dataclass
class Trade:
    ticker: str
    entry_date: datetime
    entry_price: float
    exit_date: Optional[datetime] = None
    exit_price: Optional[float] = None
    shares: int = 0
    position_size: float = 0.0
    stop_loss: float = 0.0
    take_profit: float = 0.0
    trailing_stop: float = 0.0
    signal_type: SignalType = SignalType.BREAKOUT
    exit_reason: Optional[ExitReason] = None
    pnl: float = 0.0
    pnl_percent: float = 0.0
    holding_days: int = 0
    max_profit: float = 0.0
    max_loss: float = 0.0
    notes: str = ""


@dataclass
class BacktestResult:
    initial_capital: float
    final_capital: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    profit_factor: float
    avg_win: float
    avg_loss: float
    max_drawdown: float
    max_drawdown_pct: float
    sharpe_ratio: float
    total_return: float
    annualized_return: float
    trades: List[Trade] = field(default_factory=list)
    equity_curve: List[Tuple[datetime, float]] = field(default_factory=list)


class LivermoreBacktester:
    """
    Backtester for Livermore-style trading strategies.
    
    Trading Rules Implemented:
    1. Enter on breakout with volume confirmation
    2. Enter on pullback to MA in established uptrend
    3. Stop loss based on ATR (volatility-adjusted)
    4. Trailing stop to let winners run
    5. Position sizing based on risk per trade
    """
    
    def __init__(
        self,
        initial_capital: float = 100000.0,
        risk_per_trade: float = 0.01,  # 1% of capital
        max_position_size: float = 0.25,  # 25% max in one stock
        stop_loss_atr: float = 2.0,  # 2x ATR for stop
        take_profit_atr: float = 4.0,  # 4x ATR for target
        trailing_stop_pct: float = 0.10,  # 10% trailing stop
        max_holding_days: int = 60,  # Time exit
        allow_pyramiding: bool = False  # Add to winners?
    ):
        self.initial_capital = initial_capital
        self.risk_per_trade = risk_per_trade
        self.max_position_size = max_position_size
        self.stop_loss_atr = stop_loss_atr
        self.take_profit_atr = take_profit_atr
        self.trailing_stop_pct = trailing_stop_pct
        self.max_holding_days = max_holding_days
        self.allow_pyramiding = allow_pyramiding
        
        self.capital = initial_capital
        self.trades: List[Trade] = []
        self.open_positions: Dict[str, Trade] = {}  # ticker -> Trade
        self.equity_curve: List[Tuple[datetime, float]] = []
        
    def fetch_data(self, ticker: str, start: str, end: str) -> Optional[pd.DataFrame]:
        """Fetch historical data for backtesting."""
        try:
            stock = yf.Ticker(ticker)
            df = stock.history(start=start, end=end)
            if df.empty or len(df) < 50:
                return None
            return df
        except Exception as e:
            print(f"Error fetching {ticker}: {e}")
            return None
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate all technical indicators needed."""
        # Moving averages
        df['MA20'] = df['Close'].rolling(20).mean()
        df['MA50'] = df['Close'].rolling(50).mean()
        df['MA200'] = df['Close'].rolling(200).mean()
        
        # Volume
        df['VolumeAvg20'] = df['Volume'].rolling(20).mean()
        df['VolumeRatio'] = df['Volume'] / df['VolumeAvg20']
        
        # 52-week high/low
        df['52W_High'] = df['Close'].rolling(252, min_periods=50).max()
        df['52W_Low'] = df['Close'].rolling(252, min_periods=50).min()
        
        # RSI
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))
        
        # ATR for volatility-based stops
        high_low = df['High'] - df['Low']
        high_close = np.abs(df['High'] - df['Close'].shift())
        low_close = np.abs(df['Low'] - df['Close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)
        df['ATR'] = true_range.rolling(14).mean()
        df['ATR_Percent'] = (df['ATR'] / df['Close']) * 100
        
        return df
    
    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate buy signals based on Livermore criteria."""
        df = self.calculate_indicators(df)
        
        df['Signal'] = 0
        df['SignalType'] = None
        df['StopLoss'] = 0.0
        df['TakeProfit'] = 0.0
        
        for i in range(50, len(df)):
            current = df.iloc[i]
            
            # Skip if no ATR data
            if pd.isna(current['ATR']) or current['ATR'] == 0:
                continue
            
            # Must be above 50MA (uptrend)
            if current['Close'] <= current['MA50']:
                continue
            
            # Check for breakout
            recent_high = df['High'].iloc[i-20:i].max()
            breakout = current['Close'] > recent_high * 0.995 and current['VolumeRatio'] > 1.5
            
            # Check for pullback to MA
            distance_to_20ma = abs(current['Close'] - current['MA20']) / current['Close']
            pullback = (distance_to_20ma < 0.03 and 
                       current['VolumeRatio'] < 1.0 and 
                       current['Close'] > current['MA50'] > current['MA200'])
            
            if breakout:
                df.loc[df.index[i], 'Signal'] = 1
                df.loc[df.index[i], 'SignalType'] = SignalType.BREAKOUT
                df.loc[df.index[i], 'StopLoss'] = current['Close'] - (current['ATR'] * self.stop_loss_atr)
                df.loc[df.index[i], 'TakeProfit'] = current['Close'] + (current['ATR'] * self.take_profit_atr)
            elif pullback:
                df.loc[df.index[i], 'Signal'] = 1
                df.loc[df.index[i], 'SignalType'] = SignalType.PULLBACK_MA
                df.loc[df.index[i], 'StopLoss'] = current['MA50']  # Stop below 50MA
                df.loc[df.index[i], 'TakeProfit'] = current['Close'] + (current['ATR'] * self.take_profit_atr)
        
        return df
    
    def calculate_position_size(self, entry_price: float, stop_loss: float) -> Tuple[int, float]:
        """Calculate position size based on risk."""
        risk_amount = self.capital * self.risk_per_trade
        risk_per_share = entry_price - stop_loss
        
        if risk_per_share <= 0:
            return 0, 0.0
        
        shares = int(risk_amount / risk_per_share)
        position_value = shares * entry_price
        
        # Cap at max position size
        max_position = self.capital * self.max_position_size
        if position_value > max_position:
            shares = int(max_position / entry_price)
            position_value = shares * entry_price
        
        return shares, position_value
    
    def run_backtest(
        self,
        tickers: List[str],
        start_date: str,
        end_date: str,
        market_filter: bool = True  # Only trade when SPY is above 200MA
    ) -> BacktestResult:
        """Run backtest on multiple stocks."""
        
        print(f"🔄 Running backtest from {start_date} to {end_date}")
        print(f"💰 Initial capital: ${self.initial_capital:,.2f}")
        print(f"📊 Risk per trade: {self.risk_per_trade*100}%")
        print(f"🎯 Analyzing {len(tickers)} stocks...\n")
        
        # Get market data for filtering
        market_df = None
        if market_filter:
            market_df = self.fetch_data("SPY", start_date, end_date)
            if market_df is not None:
                market_df['MA200'] = market_df['Close'].rolling(200).mean()
        
        for ticker in tickers:
            df = self.fetch_data(ticker, start_date, end_date)
            if df is None:
                continue
            
            df = self.generate_signals(df)
            if df is None:
                continue
            
            print(f"📈 Processing {ticker}...")
            
            # Iterate through each day
            for i in range(len(df)):
                date = df.index[i]
                current = df.iloc[i]
                
                # Check market filter
                if market_filter and market_df is not None:
                    market_date = market_df.index[market_df.index <= date]
                    if len(market_date) > 0:
                        market_current = market_df.loc[market_date[-1]]
                        if market_current['Close'] < market_current['MA200']:
                            # Close any open positions if market turns bearish
                            if ticker in self.open_positions:
                                self._close_position(ticker, date, current['Close'], ExitReason.SIGNAL_REVERSE)
                            continue
                
                # Check for new signal
                if current['Signal'] == 1 and ticker not in self.open_positions:
                    entry_price = current['Close']
                    stop_loss = current['StopLoss']
                    take_profit = current['TakeProfit']
                    signal_type = current['SignalType']
                    
                    shares, position_size = self.calculate_position_size(entry_price, stop_loss)
                    
                    if shares > 0 and position_size <= self.capital:
                        trade = Trade(
                            ticker=ticker,
                            entry_date=date,
                            entry_price=entry_price,
                            shares=shares,
                            position_size=position_size,
                            stop_loss=stop_loss,
                            take_profit=take_profit,
                            trailing_stop=entry_price * (1 - self.trailing_stop_pct),
                            signal_type=signal_type,
                            notes=f"Volume: {current['VolumeRatio']:.1f}x | RSI: {current['RSI']:.1f}"
                        )
                        self.open_positions[ticker] = trade
                        self.capital -= position_size
                
                # Manage open positions
                if ticker in self.open_positions:
                    trade = self.open_positions[ticker]
                    holding_days = (date - trade.entry_date).days
                    
                    # Update trailing stop if in profit
                    current_profit_pct = (current['Close'] - trade.entry_price) / trade.entry_price
                    if current_profit_pct > 0.05:  # 5% profit, start trailing
                        new_trailing = current['Close'] * (1 - self.trailing_stop_pct)
                        if new_trailing > trade.trailing_stop:
                            trade.trailing_stop = new_trailing
                    
                    # Track max profit/loss
                    trade.max_profit = max(trade.max_profit, current_profit_pct)
                    trade.max_loss = min(trade.max_loss, current_profit_pct)
                    
                    # Check exits
                    if current['Low'] <= trade.stop_loss:
                        self._close_position(ticker, date, trade.stop_loss, ExitReason.STOP_LOSS)
                    elif current['High'] >= trade.take_profit:
                        self._close_position(ticker, date, trade.take_profit, ExitReason.TAKE_PROFIT)
                    elif current['Close'] <= trade.trailing_stop and current_profit_pct > 0:
                        self._close_position(ticker, date, current['Close'], ExitReason.TRAILING_STOP)
                    elif holding_days >= self.max_holding_days:
                        self._close_position(ticker, date, current['Close'], ExitReason.TIME_EXIT)
            
            # Close any remaining open positions at the end
            if ticker in self.open_positions:
                final_price = df.iloc[-1]['Close']
                final_date = df.index[-1]
                self._close_position(ticker, final_date, final_price, ExitReason.TIME_EXIT)
            
            # Record equity curve point
            total_equity = self.capital + sum(
                pos.shares * df.iloc[-1]['Close'] 
                for pos in self.open_positions.values() 
                if pos.ticker in [t.ticker for t in self.trades if t.exit_date is None]
            )
            self.equity_curve.append((df.index[-1], total_equity))
        
        return self._generate_results()
    
    def _close_position(self, ticker: str, date: datetime, exit_price: float, reason: ExitReason):
        """Close an open position."""
        if ticker not in self.open_positions:
            return
        
        trade = self.open_positions[ticker]
        trade.exit_date = date
        trade.exit_price = exit_price
        trade.exit_reason = reason
        
        # Calculate P&L
        trade.pnl = (exit_price - trade.entry_price) * trade.shares
        trade.pnl_percent = (exit_price - trade.entry_price) / trade.entry_price * 100
        trade.holding_days = (date - trade.entry_date).days
        
        # Return capital
        self.capital += trade.shares * exit_price
        
        self.trades.append(trade)
        del self.open_positions[ticker]
    
    def _generate_results(self) -> BacktestResult:
        """Calculate performance metrics."""
        if not self.trades:
            return BacktestResult(
                initial_capital=self.initial_capital,
                final_capital=self.capital,
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                win_rate=0.0,
                profit_factor=0.0,
                avg_win=0.0,
                avg_loss=0.0,
                max_drawdown=0.0,
                max_drawdown_pct=0.0,
                sharpe_ratio=0.0,
                total_return=0.0,
                annualized_return=0.0,
                trades=[],
                equity_curve=self.equity_curve
            )
        
        winning_trades = [t for t in self.trades if t.pnl > 0]
        losing_trades = [t for t in self.trades if t.pnl <= 0]
        
        total_profit = sum(t.pnl for t in winning_trades)
        total_loss = abs(sum(t.pnl for t in losing_trades))
        
        # Calculate max drawdown from equity curve
        max_drawdown = 0.0
        max_drawdown_pct = 0.0
        peak = self.initial_capital
        
        for date, equity in self.equity_curve:
            if equity > peak:
                peak = equity
            drawdown = peak - equity
            drawdown_pct = (drawdown / peak) * 100
            if drawdown > max_drawdown:
                max_drawdown = drawdown
                max_drawdown_pct = drawdown_pct
        
        # Calculate Sharpe ratio (simplified)
        if len(self.equity_curve) > 1:
            returns = [(self.equity_curve[i][1] / self.equity_curve[i-1][1]) - 1 
                      for i in range(1, len(self.equity_curve))]
            if returns and np.std(returns) > 0:
                sharpe = np.mean(returns) / np.std(returns) * np.sqrt(252)
            else:
                sharpe = 0.0
        else:
            sharpe = 0.0
        
        # Calculate total and annualized returns
        total_return = (self.capital - self.initial_capital) / self.initial_capital
        days = (self.equity_curve[-1][0] - self.equity_curve[0][0]).days if len(self.equity_curve) > 1 else 1
        annualized_return = (1 + total_return) ** (365 / max(days, 1)) - 1 if days > 0 else 0
        
        return BacktestResult(
            initial_capital=self.initial_capital,
            final_capital=self.capital,
            total_trades=len(self.trades),
            winning_trades=len(winning_trades),
            losing_trades=len(losing_trades),
            win_rate=len(winning_trades) / len(self.trades) * 100 if self.trades else 0,
            profit_factor=total_profit / total_loss if total_loss > 0 else float('inf'),
            avg_win=total_profit / len(winning_trades) if winning_trades else 0,
            avg_loss=total_loss / len(losing_trades) if losing_trades else 0,
            max_drawdown=max_drawdown,
            max_drawdown_pct=max_drawdown_pct,
            sharpe_ratio=sharpe,
            total_return=total_return * 100,
            annualized_return=annualized_return * 100,
            trades=self.trades,
            equity_curve=self.equity_curve
        )
    
    def plot_equity_curve(self, save_path: str = None):
        """Plot equity curve."""
        if not self.equity_curve:
            print("No equity curve data to plot")
            return
        
        dates = [x[0] for x in self.equity_curve]
        values = [x[1] for x in self.equity_curve]
        
        plt.figure(figsize=(12, 6))
        plt.plot(dates, values, label='Portfolio Value', linewidth=2)
        plt.axhline(y=self.initial_capital, color='r', linestyle='--', label='Initial Capital')
        
        plt.title('Livermore Strategy Equity Curve')
        plt.xlabel('Date')
        plt.ylabel('Portfolio Value ($)')
        plt.legend()
        plt.grid(True, alpha=0.3)
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            print(f"📊 Equity curve saved to {save_path}")
        else:
            plt.show()
    
    def generate_report(self) -> str:
        """Generate detailed backtest report."""
        result = self._generate_results()
        
        lines = []
        lines.append("=" * 80)
        lines.append("📊 LIVERMORE STRATEGY BACKTEST REPORT")
        lines.append("=" * 80)
        lines.append(f"\nBacktest Period: {result.equity_curve[0][0].strftime('%Y-%m-%d') if result.equity_curve else 'N/A'} to "
                    f"{result.equity_curve[-1][0].strftime('%Y-%m-%d') if result.equity_curve else 'N/A'}")
        
        lines.append("\n💰 PERFORMANCE SUMMARY")
        lines.append("-" * 80)
        lines.append(f"Initial Capital:     ${result.initial_capital:>15,.2f}")
        lines.append(f"Final Capital:       ${result.final_capital:>15,.2f}")
        lines.append(f"Total Return:        {result.total_return:>15.2f}%")
        lines.append(f"Annualized Return:   {result.annualized_return:>15.2f}%")
        lines.append(f"Max Drawdown:        ${result.max_drawdown:>15,.2f} ({result.max_drawdown_pct:.2f}%)")
        lines.append(f"Sharpe Ratio:        {result.sharpe_ratio:>15.2f}")
        
        lines.append("\n📈 TRADE STATISTICS")
        lines.append("-" * 80)
        lines.append(f"Total Trades:        {result.total_trades:>15}")
        lines.append(f"Winning Trades:      {result.winning_trades:>15} ({result.win_rate:.1f}%)")
        lines.append(f"Losing Trades:       {result.losing_trades:>15} ({100-result.win_rate:.1f}%)")
        lines.append(f"Profit Factor:       {result.profit_factor:>15.2f}")
        lines.append(f"Average Win:         ${result.avg_win:>15,.2f}")
        lines.append(f"Average Loss:        ${result.avg_loss:>15,.2f}")
        lines.append(f"Expectancy:          ${(result.win_rate/100 * result.avg_win) - ((100-result.win_rate)/100 * result.avg_loss):>15,.2f}")
        
        if result.trades:
            lines.append("\n📝 RECENT TRADES (Last 10)")
            lines.append("-" * 80)
            lines.append(f"{'Ticker':<8} {'Entry':>10} {'Exit':>10} {'Return':>10} {'Days':>6} {'Exit Reason'}")
            lines.append("-" * 80)
            
            for trade in sorted(result.trades, key=lambda x: x.exit_date or x.entry_date, reverse=True)[:10]:
                exit_str = f"${trade.exit_price:.2f}" if trade.exit_price else "OPEN"
                pnl_str = f"{trade.pnl_percent:+.1f}%" if trade.exit_price else "--"
                days_str = str(trade.holding_days) if trade.holding_days > 0 else "--"
                reason_str = trade.exit_reason.value if trade.exit_reason else "OPEN"
                lines.append(f"{trade.ticker:<8} ${trade.entry_price:>9.2f} {exit_str:>10} {pnl_str:>10} {days_str:>6} {reason_str}")
        
        lines.append("\n📊 EXIT REASON BREAKDOWN")
        lines.append("-" * 80)
        exit_reasons = {}
        for trade in result.trades:
            if trade.exit_reason:
                exit_reasons[trade.exit_reason.value] = exit_reasons.get(trade.exit_reason.value, 0) + 1
        
        for reason, count in sorted(exit_reasons.items(), key=lambda x: x[1], reverse=True):
            lines.append(f"  {reason:<20}: {count} trades")
        
        lines.append("\n⚠️  RISK MANAGEMENT SETTINGS")
        lines.append("-" * 80)
        lines.append(f"Risk per Trade:      {self.risk_per_trade*100:>15.1f}%")
        lines.append(f"Max Position Size:   {self.max_position_size*100:>15.1f}%")
        lines.append(f"Stop Loss (ATR):     {self.stop_loss_atr:>15.1f}x")
        lines.append(f"Take Profit (ATR):   {self.take_profit_atr:>15.1f}x")
        lines.append(f"Trailing Stop:       {self.trailing_stop_pct*100:>15.1f}%")
        lines.append(f"Max Holding Days:    {self.max_holding_days:>15}")
        
        lines.append("\n🎯 KEY TAKEAWAYS")
        lines.append("-" * 80)
        if result.profit_factor > 2.0 and result.win_rate > 40:
            lines.append("✅ Strategy shows strong edge (Profit Factor > 2.0)")
        elif result.profit_factor > 1.5:
            lines.append("⚠️  Strategy shows modest edge (Profit Factor > 1.5)")
        else:
            lines.append("❌ Strategy may need refinement (Profit Factor < 1.5)")
        
        if result.max_drawdown_pct > 20:
            lines.append("⚠️  High drawdowns observed - consider reducing position sizes")
        
        if result.win_rate < 40:
            lines.append("⚠️  Win rate is low - ensure your winners are much larger than losers")
        
        lines.append("\n📚 Remember Livermore's Wisdom:")
        lines.append('  "There is nothing new in Wall Street. Whatever happens today')
        lines.append('   has happened before and will happen again."')
        
        return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Backtest Livermore-style trading strategies"
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        default=["AAPL", "MSFT", "NVDA", "TSLA", "AMD", "CRM", "NOW", "SNOW"],
        help="Stock tickers to backtest"
    )
    parser.add_argument(
        "--start",
        default=(datetime.now() - timedelta(days=730)).strftime("%Y-%m-%d"),
        help="Start date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--end",
        default=datetime.now().strftime("%Y-%m-%d"),
        help="End date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--capital",
        type=float,
        default=100000.0,
        help="Initial capital"
    )
    parser.add_argument(
        "--risk",
        type=float,
        default=0.01,
        help="Risk per trade (as decimal, e.g., 0.01 = 1%)"
    )
    parser.add_argument(
        "--plot",
        action="store_true",
        help="Generate equity curve plot"
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Save report to file"
    )
    
    args = parser.parse_args()
    
    # Create backtester
    backtester = LivermoreBacktester(
        initial_capital=args.capital,
        risk_per_trade=args.risk
    )
    
    # Run backtest
    result = backtester.run_backtest(args.tickers, args.start, args.end)
    
    # Print report
    report = backtester.generate_report()
    print(report)
    
    # Save report
    if args.output:
        with open(args.output, 'w') as f:
            f.write(report)
        print(f"\n💾 Report saved to {args.output}")
    
    # Plot equity curve
    if args.plot:
        plot_file = args.output.replace('.txt', '.png') if args.output else 'equity_curve.png'
        backtester.plot_equity_curve(plot_file)


if __name__ == "__main__":
    main()
