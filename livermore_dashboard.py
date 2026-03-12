#!/usr/bin/env python3
"""
Livermore Market Dashboard
Tracks overall market conditions using Jesse Livermore's macro approach.

Livermore always checked "the line" (market trend) before trading individual stocks.
He believed: "It is not good to be too curious about all the reasons behind price movements."
Instead, he focused on the trend, volume, and leadership.
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import argparse
import json


@dataclass
class MarketCondition:
    ticker: str
    name: str
    price: float
    change_1d: float
    change_1w: float
    change_1m: float
    above_20ma: bool
    above_50ma: bool
    above_200ma: bool
    trend: str  # 'STRONG_UPTREND', 'UPTREND', 'SIDEWAYS', 'DOWNTREND', 'STRONG_DOWNTREND'
    rsi: float
    volume_trend: str  # 'INCREASING', 'DECREASING', 'NEUTRAL'


@dataclass
class BreadthMetrics:
    advancing_stocks: int
    declining_stocks: int
    unchanged_stocks: int
    advance_decline_ratio: float
    new_52w_highs: int
    new_52w_lows: int
    bullish_percent: float


class LivermoreMarketDashboard:
    """
    Dashboard for monitoring overall market conditions.
    
    Livermore's approach to market timing:
    1. Check the "line" (major indexes)
    2. Look at volume patterns
    3. Check market breadth (how many stocks participating)
    4. Only trade when trend is favorable
    """
    
    def __init__(self):
        self.sp500_tickers = self._get_sp500_sample()  # Sample for breadth
        
    def _get_sp500_sample(self) -> List[str]:
        """Sample of S&P 500 stocks for breadth calculation."""
        # Representative sample across sectors
        return [
            # Tech
            "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META",
            # Finance
            "JPM", "BAC", "GS", "MS", "WFC",
            # Healthcare
            "JNJ", "UNH", "PFE", "ABBV", "LLY",
            # Consumer
            "AMZN", "WMT", "HD", "COST", "NKE",
            # Energy
            "XOM", "CVX", "COP", "SLB",
            # Industrial
            "CAT", "BA", "HON", "UPS", "GE",
            # Materials
            "LIN", "APD", "FCX", "NEM",
            # Utilities
            "NEE", "DUK", "SO", "AEP",
            # Real Estate
            "AMT", "PLD", "CCI",
            # Telecom
            "VZ", "T"
        ]
    
    def fetch_data(self, ticker: str, period: str = "1y") -> Optional[pd.DataFrame]:
        """Fetch historical data."""
        try:
            stock = yf.Ticker(ticker)
            df = stock.history(period=period)
            if df.empty or len(df) < 50:
                return None
            return df
        except Exception as e:
            print(f"Error fetching {ticker}: {e}")
            return None
    
    def calculate_condition(self, ticker: str, name: str) -> Optional[MarketCondition]:
        """Calculate market condition for an index/ETF."""
        df = self.fetch_data(ticker)
        if df is None or len(df) < 200:
            return None
        
        # Calculate MAs
        df['MA20'] = df['Close'].rolling(20).mean()
        df['MA50'] = df['Close'].rolling(50).mean()
        df['MA200'] = df['Close'].rolling(200).mean()
        
        # RSI
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        df['RSI'] = 100 - (100 / (1 + rs))
        
        latest = df.iloc[-1]
        week_ago = df.iloc[-6] if len(df) >= 6 else df.iloc[0]
        month_ago = df.iloc[-22] if len(df) >= 22 else df.iloc[0]
        
        # Determine trend
        price = latest['Close']
        ma20, ma50, ma200 = latest['MA20'], latest['MA50'], latest['MA200']
        
        if price > ma20 > ma50 > ma200:
            trend = "STRONG_UPTREND"
        elif price > ma50 > ma200:
            trend = "UPTREND"
        elif price < ma20 < ma50 < ma200:
            trend = "STRONG_DOWNTREND"
        elif price < ma50 < ma200:
            trend = "DOWNTREND"
        else:
            trend = "SIDEWAYS"
        
        # Volume trend (last 5 days vs previous 5)
        recent_vol = df['Volume'].tail(5).mean()
        prev_vol = df['Volume'].tail(10).head(5).mean()
        if recent_vol > prev_vol * 1.1:
            volume_trend = "INCREASING"
        elif recent_vol < prev_vol * 0.9:
            volume_trend = "DECREASING"
        else:
            volume_trend = "NEUTRAL"
        
        return MarketCondition(
            ticker=ticker,
            name=name,
            price=round(price, 2),
            change_1d=round((price / df.iloc[-2]['Close'] - 1) * 100, 2),
            change_1w=round((price / week_ago['Close'] - 1) * 100, 2),
            change_1m=round((price / month_ago['Close'] - 1) * 100, 2),
            above_20ma=price > ma20,
            above_50ma=price > ma50,
            above_200ma=price > ma200,
            trend=trend,
            rsi=round(latest['RSI'], 1),
            volume_trend=volume_trend
        )
    
    def get_vix_reading(self) -> Dict:
        """Get VIX (fear gauge) reading."""
        df = self.fetch_data("^VIX")
        if df is None:
            return {"error": "Could not fetch VIX"}
        
        latest = df.iloc[-1]
        vix = latest['Close']
        
        # Interpretation
        if vix < 15:
            regime = "COMPLACENCY"
            outlook = "Low fear - be cautious of complacency"
        elif vix < 20:
            regime = "NORMAL"
            outlook = "Normal market conditions"
        elif vix < 25:
            regime = "ELEVATED"
            outlook = "Elevated uncertainty - reduce position size"
        elif vix < 30:
            regime = "HIGH_FEAR"
            outlook = "High fear - look for opportunities"
        else:
            regime = "EXTREME_FEAR"
            outlook = "Extreme fear - potential bottom forming"
        
        return {
            "vix": round(vix, 2),
            "regime": regime,
            "outlook": outlook,
            "change": round((vix / df.iloc[-2]['Close'] - 1) * 100, 2)
        }
    
    def calculate_breadth(self) -> BreadthMetrics:
        """Calculate market breadth using S&P 500 sample."""
        print("📊 Calculating market breadth (this may take a moment)...")
        
        advancing = 0
        declining = 0
        unchanged = 0
        new_highs = 0
        new_lows = 0
        above_50ma = 0
        
        for ticker in self.sp500_tickers:
            try:
                df = self.fetch_data(ticker, period="6mo")
                if df is None or len(df) < 50:
                    continue
                
                latest = df.iloc[-1]
                prev = df.iloc[-2]
                
                # Advancing/Declining
                if latest['Close'] > prev['Close']:
                    advancing += 1
                elif latest['Close'] < prev['Close']:
                    declining += 1
                else:
                    unchanged += 1
                
                # 52-week highs/lows
                high_52w = df['High'].tail(252).max() if len(df) >= 252 else df['High'].max()
                low_52w = df['Low'].tail(252).min() if len(df) >= 252 else df['Low'].min()
                
                if latest['Close'] >= high_52w * 0.99:
                    new_highs += 1
                if latest['Close'] <= low_52w * 1.01:
                    new_lows += 1
                
                # Above 50MA
                df['MA50'] = df['Close'].rolling(50).mean()
                if latest['Close'] > df['MA50'].iloc[-1]:
                    above_50ma += 1
                    
            except Exception as e:
                continue
        
        total = advancing + declining + unchanged
        ad_ratio = advancing / declining if declining > 0 else float('inf')
        bullish_pct = (above_50ma / total * 100) if total > 0 else 0
        
        return BreadthMetrics(
            advancing_stocks=advancing,
            declining_stocks=declining,
            unchanged_stocks=unchanged,
            advance_decline_ratio=round(ad_ratio, 2),
            new_52w_highs=new_highs,
            new_52w_lows=new_lows,
            bullish_percent=round(bullish_pct, 1)
        )
    
    def get_key_levels(self, ticker: str = "SPY") -> Dict:
        """Get key support and resistance levels."""
        df = self.fetch_data(ticker)
        if df is None:
            return {}
        
        latest = df.iloc[-1]
        price = latest['Close']
        
        # Calculate MAs as dynamic support/resistance
        df['MA20'] = df['Close'].rolling(20).mean()
        df['MA50'] = df['Close'].rolling(50).mean()
        df['MA200'] = df['Close'].rolling(200).mean()
        
        # Recent pivot highs and lows
        recent = df.tail(60)
        pivot_high = recent['High'].max()
        pivot_low = recent['Low'].min()
        
        return {
            "current_price": round(price, 2),
            "resistance_1": round(pivot_high, 2),
            "resistance_2": round(df['MA20'].iloc[-1], 2),
            "support_1": round(df['MA20'].iloc[-1], 2),
            "support_2": round(df['MA50'].iloc[-1], 2),
            "support_3": round(pivot_low, 2),
            "support_4": round(df['MA200'].iloc[-1], 2),
            "distance_to_200ma": round((price / df['MA200'].iloc[-1] - 1) * 100, 2)
        }
    
    def generate_report(self) -> str:
        """Generate full market dashboard report."""
        lines = []
        lines.append("=" * 80)
        lines.append("📈 LIVERMORE MARKET DASHBOARD")
        lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 80)
        
        # Major Indexes
        lines.append("\n🏛️  MAJOR INDEXES")
        lines.append("-" * 80)
        
        indexes = [
            ("SPY", "S&P 500"),
            ("QQQ", "Nasdaq 100"),
            ("IWM", "Russell 2000"),
            ("DIA", "Dow Jones"),
        ]
        
        for ticker, name in indexes:
            condition = self.calculate_condition(ticker, name)
            if condition:
                trend_emoji = {
                    "STRONG_UPTREND": "🚀",
                    "UPTREND": "📈",
                    "SIDEWAYS": "↔️",
                    "DOWNTREND": "📉",
                    "STRONG_DOWNTREND": "🔻"
                }.get(condition.trend, "❓")
                
                ma_status = f"20MA:{'✅' if condition.above_20ma else '❌'} "
                ma_status += f"50MA:{'✅' if condition.above_50ma else '❌'} "
                ma_status += f"200MA:{'✅' if condition.above_200ma else '❌'}"
                
                lines.append(f"\n{trend_emoji} {name} ({ticker})")
                lines.append(f"   Price: ${condition.price} | 1D: {condition.change_1d:+.2f}% | 1W: {condition.change_1w:+.2f}% | 1M: {condition.change_1m:+.2f}%")
                lines.append(f"   Trend: {condition.trend} | RSI: {condition.rsi} | Volume: {condition.volume_trend}")
                lines.append(f"   MAs: {ma_status}")
        
        # VIX
        lines.append("\n" + "-" * 80)
        lines.append("😰 FEAR GAUGE (VIX)")
        lines.append("-" * 80)
        vix = self.get_vix_reading()
        if "error" not in vix:
            lines.append(f"VIX: {vix['vix']} ({vix['change']:+.2f}%)")
            lines.append(f"Regime: {vix['regime']}")
            lines.append(f"Outlook: {vix['outlook']}")
        
        # Key Levels for SPY
        lines.append("\n" + "-" * 80)
        lines.append("🎯 KEY LEVELS (SPY)")
        lines.append("-" * 80)
        levels = self.get_key_levels("SPY")
        if levels:
            lines.append(f"Current: ${levels['current_price']}")
            lines.append(f"Resistance: ${levels['resistance_1']} (recent high), ${levels['resistance_2']} (20MA)")
            lines.append(f"Support: ${levels['support_2']} (50MA), ${levels['support_4']} (200MA, {levels['distance_to_200ma']:+.1f}%)")
        
        # Market Breadth
        lines.append("\n" + "-" * 80)
        lines.append("🌊 MARKET BREADTH (S&P 500 Sample)")
        lines.append("-" * 80)
        breadth = self.calculate_breadth()
        lines.append(f"Advancing: {breadth.advancing_stocks} | Declining: {breadth.declining_stocks} | Unchanged: {breadth.unchanged_stocks}")
        lines.append(f"A/D Ratio: {breadth.advance_decline_ratio}")
        lines.append(f"New 52W Highs: {breadth.new_52w_highs} | New 52W Lows: {breadth.new_52w_lows}")
        lines.append(f"Bullish % (above 50MA): {breadth.bullish_percent}%")
        
        # Interpretation
        lines.append("\n" + "=" * 80)
        lines.append("🧠 LIVERMORE'S READING")
        lines.append("=" * 80)
        
        # Determine overall market stance
        spy = self.calculate_condition("SPY", "S&P 500")
        if spy:
            if spy.trend in ["STRONG_UPTREND", "UPTREND"] and breadth.bullish_percent > 60:
                stance = "🟢 FAVORABLE FOR LONGS"
                advice = "Trade breakouts from consolidation. Focus on leading stocks making new highs."
            elif spy.trend in ["STRONG_DOWNTREND", "DOWNTREND"]:
                stance = "🔴 RAISE CASH / SHORT"
                advice = "Avoid new longs. Consider raising cash or hedging. Short weak stocks breaking down."
            elif vix.get('vix', 0) > 25:
                stance = "🟡 ELEVATED FEAR - WATCHLIST MODE"
                advice = "High VIX suggests panic. Build watchlist for when trend stabilizes."
            else:
                stance = "🟡 MIXED - BE SELECTIVE"
                advice = "Only trade the best setups. Reduce position sizes."
            
            lines.append(f"\nMarket Stance: {stance}")
            lines.append(f"Action: {advice}")
        
        lines.append("\n📜 Remember Livermore's Rules:")
        lines.append("   1. Trade only when the market is clearly bullish or bearish")
        lines.append("   2. Never argue with the tape (price action)")
        lines.append("   3. Wishful thinking must be banished")
        lines.append("   4. Big movements take time to develop - be patient")
        
        return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Livermore Market Dashboard - Monitor overall market conditions"
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Skip breadth calculation (faster)"
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Save report to file"
    )
    
    args = parser.parse_args()
    
    dashboard = LivermoreMarketDashboard()
    
    if args.quick:
        # Simplified version without breadth
        print("🏛️  MAJOR INDEXES (Quick Mode)")
        print("-" * 60)
        indexes = [("SPY", "S&P 500"), ("QQQ", "Nasdaq 100"), ("IWM", "Russell 2000")]
        for ticker, name in indexes:
            condition = dashboard.calculate_condition(ticker, name)
            if condition:
                print(f"\n{name}: ${condition.price} | {condition.trend} | RSI: {condition.rsi}")
        
        print("\n😰 VIX:")
        vix = dashboard.get_vix_reading()
        print(f"   {vix['vix']} - {vix['outlook']}")
    else:
        report = dashboard.generate_report()
        print(report)
        
        if args.output:
            with open(args.output, 'w') as f:
                f.write(report)
            print(f"\n💾 Report saved to {args.output}")


if __name__ == "__main__":
    main()
