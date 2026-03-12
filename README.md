# 🎯 Livermore Trading Tools

A Python toolkit inspired by Jesse Livermore's trading principles from *Reminiscences of a Stock Operator* (1923).

> *"There is only one side to the stock market; and it is not the bull side or the bear side, but the right side."* — Jesse Livermore

## 📦 What's Included

### 1. `livermore_screener.py` — Breakout Stock Screener
Finds stocks matching Livermore's criteria:
- ✅ Breakouts from consolidation (new highs)
- ✅ Volume confirmation (>1.5x average)
- ✅ Trend alignment (above key MAs)
- ✅ Pullback to moving averages in uptrends
- ✅ RSI and volatility (ATR) metrics

### 2. `livermore_dashboard.py` — Market Dashboard
Tracks overall market conditions:
- 📈 Major index trends (SPY, QQQ, IWM, DIA)
- 😰 VIX fear gauge and regime analysis
- 🌊 Market breadth (advancing/declining stocks)
- 🎯 Key support/resistance levels
- 🧠 Livermore-style market interpretation

## 🚀 Installation

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/livermore-trading-tools.git
cd livermore-trading-tools

# Install dependencies
pip install -r requirements.txt
```

## 📊 Usage

### Stock Screener

```bash
# Run with default watchlist (tech, finance, healthcare, etc.)
python livermore_screener.py

# Screen specific tickers
python livermore_screener.py --tickers AAPL MSFT NVDA TSLA AMD

# Custom filters
python livermore_screener.py --min-volume 1000000 --min-price 10

# Export to different formats
python livermore_screener.py --format json --output signals.json
python livermore_screener.py --format csv --output signals.csv
```

### Market Dashboard

```bash
# Full dashboard (includes breadth calculation)
python livermore_dashboard.py

# Quick version (indexes + VIX only, faster)
python livermore_dashboard.py --quick

# Save report
python livermore_dashboard.py --output market_report.txt
```

## 🧠 Livermore's Principles Implemented

| Principle | Implementation |
|-----------|---------------|
| "Trade with the trend" | Only show stocks above 20/50 MA; market trend check |
| "Volume never lies" | Volume ratio > 1.5x required for breakouts |
| "Buy breakouts from bases" | Consolidation detection (4+ weeks tight range) |
| "Cut losses quickly" | ATR% shown for position sizing |
| "Let winners run" | Pullback-to-MA detection for adding to winners |
| "Don't fight the tape" | Market dashboard shows when to be in/out |

## 📈 Sample Output

### Screener Output
```
✅ Found 3 Livermore-style setups:

Ticker   Price    Signal              Conf     Vol/20D    RSI   ATR%   Notes
--------------------------------------------------------------------------------
NVDA     $875.25  BREAKOUT            HIGH     2.3x      68.2  3.45%  Breakout with volume
         MAs: 20MA:✓ 50MA:✓ 200MA:✓

MSFT     $425.10  PULLBACK_TO_MA      MEDIUM   0.8x      55.4  1.89%  Pullback to 20MA in uptrend
         MAs: 20MA:✓ 50MA:✓ 200MA:✓
```

### Dashboard Output
```
📈 LIVERMORE MARKET DASHBOARD
============================================================

🏛️ MAJOR INDEXES
------------------------------------------------------------

🚀 S&P 500 (SPY)
   Price: $512.34 | 1D: +0.85% | 1W: +2.10% | 1M: +5.30%
   Trend: STRONG_UPTREND | RSI: 62.5 | Volume: INCREASING
   MAs: 20MA:✅ 50MA:✅ 200MA:✅

🧠 LIVERMORE'S READING
============================================================

Market Stance: 🟢 FAVORABLE FOR LONGS
Action: Trade breakouts from consolidation. Focus on leading stocks making new highs.
```

## ⚠️ Disclaimer

These tools are for **educational and informational purposes only**. They are not financial advice.

Jesse Livermore himself—the greatest trader of his era—went bankrupt three times and died by suicide. No system is foolproof.

**Never risk money you can't afford to lose.**

## 📚 Further Reading

- *Reminiscences of a Stock Operator* by Edwin Lefèvre (1923)
- *How to Trade in Stocks* by Jesse Livermore (1940)
- *Trade Like Jesse Livermore* by Richard Smitten

## 📝 License

MIT License — Use at your own risk.

---

*Built with Python, yfinance, and a deep respect for market history.*
