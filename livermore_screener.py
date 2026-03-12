#!/usr/bin/env python3
"""
Livermore Stock Screener
A breakout and trend-following screener inspired by Jesse Livermore's principles.

Key Criteria (from Reminiscences of a Stock Operator):
- Trade in the direction of the general market
- Look for stocks making new highs (breakouts)
- Volume confirms the move (conviction)
- Let winners run, cut losers quickly
- Only trade when odds favor your play
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import List, Dict, Optional
import argparse
import json


@dataclass
class StockSignal:
    ticker: str
    name: str
    price: float
    signal_type: str  # 'BREAKOUT', 'PULLBACK_TO_MA', 'NEW_HIGH', 'BASE_BUILDING'
    confidence: str   # 'HIGH', 'MEDIUM', 'LOW'
    volume_vs_avg: float  # ratio
    above_20ma: bool
    above_50ma: bool
    above_200ma: bool
    days_from_52w_high: Optional[int]
    consolidation_weeks: Optional[float]
    rsi: float
    atr_percent: float
    notes: str


class LivermoreScreener:
    """
    Stock screener based on Jesse Livermore's trading principles.
    
    Core Philosophy:
    1. Trade with the trend ("There is only one side to the market - the right side")
    2. Volume confirms price action
    3. Buy breakouts from consolidation bases
    4. Only trade leading stocks in leading sectors
    """
    
    def __init__(self, min_volume: int = 500000, min_price: float = 5.0):
        self.min_volume = min_volume  # Minimum average daily volume
        self.min_price = min_price    # Minimum stock price
        self.signals: List[StockSignal] = []
        
    def fetch_data(self, ticker: str, period: str = "6mo") -> Optional[pd.DataFrame]:
        """Fetch historical stock data from Yahoo Finance."""
        try:
            stock = yf.Ticker(ticker)
            df = stock.history(period=period)
            if df.empty or len(df) < 50:
                return None
            return df
        except Exception as e:
            print(f"Error fetching {ticker}: {e}")
            return None
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate technical indicators used in screening."""
        # Moving averages (Livermore watched these closely)
        df['MA20'] = df['Close'].rolling(window=20).mean()
        df['MA50'] = df['Close'].rolling(window=50).mean()
        df['MA200'] = df['Close'].rolling(window=200).mean()
        
        # Volume analysis
        df['VolumeAvg20'] = df['Volume'].rolling(window=20).mean()
        df['VolumeRatio'] = df['Volume'] / df['VolumeAvg20']
        
        # 52-week high/low
        df['52W_High'] = df['Close'].rolling(window=252, min_periods=50).max()
        df['52W_Low'] = df['Close'].rolling(window=252, min_periods=50).min()
        
        # RSI (Relative Strength Index) - momentum
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))
        
        # ATR (Average True Range) - volatility
        high_low = df['High'] - df['Low']
        high_close = np.abs(df['High'] - df['Close'].shift())
        low_close = np.abs(df['Low'] - df['Close'].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)
        df['ATR'] = true_range.rolling(14).mean()
        df['ATR_Percent'] = (df['ATR'] / df['Close']) * 100
        
        return df
    
    def detect_consolidation(self, df: pd.DataFrame, lookback: int = 30) -> Optional[float]:
        """
        Detect if stock has been consolidating (building a base).
        Livermore emphasized the importance of breakouts from consolidation.
        """
        if len(df) < lookback:
            return None
        
        recent = df.tail(lookback)
        price_range = (recent['High'].max() - recent['Low'].min()) / recent['Close'].mean()
        
        # If price has been in a tight range (< 10%), it's consolidating
        if price_range < 0.10:
            return lookback / 7  # Convert to weeks
        return None
    
    def check_breakout(self, df: pd.DataFrame) -> tuple:
        """
        Check for breakout conditions:
        1. Price making new highs
        2. Volume above average (conviction)
        3. Above key moving averages
        """
        if len(df) < 5:
            return False, "Insufficient data"
        
        latest = df.iloc[-1]
        prev = df.iloc[-2]
        
        # Must be above all key MAs (trend alignment)
        above_mas = latest['Close'] > latest['MA20'] > latest['MA50']
        if not above_mas:
            return False, "Not above key MAs"
        
        # Volume confirmation (Livermore: "Volume never lies")
        volume_confirmed = latest['VolumeRatio'] > 1.5
        
        # Near 52-week high (leading stocks)
        near_52w_high = latest['Close'] > latest['52W_High'] * 0.95
        
        # Breakout from recent range
        recent_high = df['High'].tail(20).max()
        broke_recent_high = latest['Close'] > recent_high * 0.99
        
        if broke_recent_high and volume_confirmed and near_52w_high:
            return True, "Breakout with volume"
        elif broke_recent_high and volume_confirmed:
            return True, "Breakout building base"
        
        return False, "No breakout detected"
    
    def check_pullback_to_ma(self, df: pd.DataFrame) -> tuple:
        """
        Check for healthy pullback to moving average in uptrend.
        Livermore would add to winning positions on pullbacks.
        """
        if len(df) < 10:
            return False, "Insufficient data"
        
        latest = df.iloc[-1]
        
        # Must be in uptrend (above 50 and 200 MA)
        if not (latest['Close'] > latest['MA50'] > latest['MA200']):
            return False, "Not in uptrend"
        
        # Check if price is near 20 MA (short-term support)
        distance_to_20ma = abs(latest['Close'] - latest['MA20']) / latest['Close']
        
        # Volume should be declining (healthy consolidation)
        volume_declining = latest['VolumeRatio'] < 1.0
        
        if distance_to_20ma < 0.03 and volume_declining:
            return True, "Pullback to 20MA in uptrend"
        
        return False, "No pullback setup"
    
    def screen_stock(self, ticker: str, company_name: str = "") -> Optional[StockSignal]:
        """Screen a single stock for Livermore-style setups."""
        df = self.fetch_data(ticker)
        if df is None:
            return None
        
        df = self.calculate_indicators(df)
        latest = df.iloc[-1]
        
        # Basic filters
        if latest['VolumeAvg20'] < self.min_volume:
            return None
        if latest['Close'] < self.min_price:
            return None
        
        # Check for setups
        is_breakout, breakout_note = self.check_breakout(df)
        is_pullback, pullback_note = self.check_pullback_to_ma(df)
        
        if not (is_breakout or is_pullback):
            return None
        
        # Determine signal type and confidence
        if is_breakout:
            signal_type = "BREAKOUT"
            confidence = "HIGH" if latest['VolumeRatio'] > 2.0 else "MEDIUM"
        else:
            signal_type = "PULLBACK_TO_MA"
            confidence = "MEDIUM"
        
        # Days from 52-week high
        if latest['Close'] >= latest['52W_High'] * 0.99:
            days_from_high = 0
        else:
            recent_highs = df[df['Close'] >= latest['52W_High'] * 0.99]
            days_from_high = len(df) - recent_highs.index[-1] if len(recent_highs) > 0 else None
        
        consolidation = self.detect_consolidation(df)
        
        notes = breakout_note if is_breakout else pullback_note
        if consolidation:
            notes += f" | Consolidated {consolidation:.1f} weeks"
        
        return StockSignal(
            ticker=ticker,
            name=company_name,
            price=round(latest['Close'], 2),
            signal_type=signal_type,
            confidence=confidence,
            volume_vs_avg=round(latest['VolumeRatio'], 2),
            above_20ma=latest['Close'] > latest['MA20'],
            above_50ma=latest['Close'] > latest['MA50'],
            above_200ma=latest['Close'] > latest['MA200'],
            days_from_52w_high=days_from_high,
            consolidation_weeks=round(consolidation, 1) if consolidation else None,
            rsi=round(latest['RSI'], 1),
            atr_percent=round(latest['ATR_Percent'], 2),
            notes=notes
        )
    
    def run_screen(self, watchlist: List[str], output_format: str = "table") -> str:
        """
        Run the screener on a watchlist.
        
        Args:
            watchlist: List of stock tickers
            output_format: "table", "json", or "csv"
        """
        print(f"🔍 Screening {len(watchlist)} stocks using Livermore criteria...\n")
        
        self.signals = []
        for ticker in watchlist:
            signal = self.screen_stock(ticker)
            if signal:
                self.signals.append(signal)
        
        # Sort by confidence and signal type
        confidence_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        self.signals.sort(key=lambda x: (confidence_order.get(x.confidence, 3), x.signal_type))
        
        if output_format == "json":
            return self._to_json()
        elif output_format == "csv":
            return self._to_csv()
        else:
            return self._to_table()
    
    def _to_table(self) -> str:
        """Format results as a readable table."""
        if not self.signals:
            return "❌ No signals found. Market may not be favorable for new positions.\n"
        
        lines = [
            f"✅ Found {len(self.signals)} Livermore-style setups:\n",
            "=" * 120,
            f"{'Ticker':<8} {'Price':>8} {'Signal':<18} {'Conf':<8} {'Vol/20D':>8} {'RSI':>6} {'ATR%':>6} {'Notes'}",
            "-" * 120
        ]
        
        for s in self.signals:
            ma_status = f"20MA:{'✓' if s.above_20ma else '✗'} 50MA:{'✓' if s.above_50ma else '✗'} 200MA:{'✓' if s.above_200ma else '✗'}"
            lines.append(
                f"{s.ticker:<8} ${s.price:>7.2f} {s.signal_type:<18} {s.confidence:<8} "
                f"{s.volume_vs_avg:>7.1f}x {s.rsi:>6.1f} {s.atr_percent:>6.2f}% {s.notes}"
            )
            lines.append(f"         MAs: {ma_status}")
            lines.append("")
        
        lines.append("=" * 120)
        lines.append("\n📊 Legend:")
        lines.append("  • BREAKOUT: Price breaking above recent consolidation")
        lines.append("  • PULLBACK_TO_MA: Healthy pullback to moving average in uptrend")
        lines.append("  • Vol/20D: Volume ratio vs 20-day average (>1.5x is good)")
        lines.append("  • ATR%: Volatility (higher = wider stops needed)")
        lines.append("\n⚠️  Remember Livermore's rules:")
        lines.append("  1. Trade with the trend, not against it")
        lines.append("  2. Cut losses quickly, let winners run")
        lines.append("  3. Never risk more than 1-2% of capital per trade")
        
        return "\n".join(lines)
    
    def _to_json(self) -> str:
        """Export results as JSON."""
        data = [vars(s) for s in self.signals]
        return json.dumps(data, indent=2)
    
    def _to_csv(self) -> str:
        """Export results as CSV."""
        if not self.signals:
            return "No signals found"
        
        lines = ["ticker,name,price,signal_type,confidence,volume_vs_avg,above_20ma,above_50ma,above_200ma,days_from_52w_high,consolidation_weeks,rsi,atr_percent,notes"]
        for s in self.signals:
            notes_clean = s.notes.replace('"', '""')
            lines.append(f'"{s.ticker}","{s.name}",{s.price},"{s.signal_type}","{s.confidence}",{s.volume_vs_avg},{s.above_20ma},{s.above_50ma},{s.above_200ma},{s.days_from_52w_high or ""},{s.consolidation_weeks or ""},{s.rsi},{s.atr_percent},"{notes_clean}"')
        return "\n".join(lines)


def get_default_watchlist() -> List[str]:
    """Default watchlist - mix of large caps and growth stocks."""
    return [
        # Tech Giants
        "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "NFLX",
        # Semiconductors
        "AMD", "AVGO", "QCOM", "MU", "LRCX", "KLAC",
        # Finance
        "JPM", "GS", "V", "MA", "AXP",
        # Healthcare
        "JNJ", "PFE", "UNH", "LLY", "ABBV",
        # Industrials
        "CAT", "BA", "GE", "HON",
        # Energy
        "XOM", "CVX", "COP",
        # Consumer
        "COST", "WMT", "HD", "NKE", "DIS",
        # Growth/Tech
        "CRM", "NOW", "SNOW", "PLTR", "CRWD", "DDOG",
        # ETFs for market context
        "SPY", "QQQ", "IWM", "VTI"
    ]


def main():
    parser = argparse.ArgumentParser(
        description="Livermore Stock Screener - Find breakout opportunities using Jesse Livermore's principles"
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        help="List of stock tickers to screen (space-separated)"
    )
    parser.add_argument(
        "--min-volume",
        type=int,
        default=500000,
        help="Minimum average daily volume (default: 500000)"
    )
    parser.add_argument(
        "--min-price",
        type=float,
        default=5.0,
        help="Minimum stock price (default: 5.0)"
    )
    parser.add_argument(
        "--format",
        choices=["table", "json", "csv"],
        default="table",
        help="Output format"
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Save output to file"
    )
    
    args = parser.parse_args()
    
    watchlist = args.tickers if args.tickers else get_default_watchlist()
    
    screener = LivermoreScreener(min_volume=args.min_volume, min_price=args.min_price)
    results = screener.run_screen(watchlist, output_format=args.format)
    
    print(results)
    
    if args.output:
        with open(args.output, 'w') as f:
            f.write(results)
        print(f"\n💾 Results saved to {args.output}")


if __name__ == "__main__":
    main()
