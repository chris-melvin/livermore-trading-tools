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

### 3. `livermore_backtester.py` — Strategy Backtester
Test trading strategies on historical data:
- 📊 Simulates trades based on breakout/pullback signals
- 💰 Volatility-adjusted position sizing (ATR-based)
- 🛑 Trailing stops and fixed stop losses
- 📈 Performance analytics (Sharpe, drawdown, win rate)
- 📉 Equity curve visualization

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

### Backtester

```bash
# Backtest default tickers over last 2 years
python livermore_backtester.py

# Custom tickers and date range
python livermore_backtester.py --tickers AAPL MSFT NVDA --start 2020-01-01 --end 2023-12-31

# Adjust risk per trade (2% instead of default 1%)
python livermore_backtester.py --risk 0.02

# Generate equity curve plot
python livermore_backtester.py --plot --output backtest_results.txt
```

## 🧠 Livermore's Principles Implemented

| Principle | Implementation |
|-----------|---------------|
| "Trade with the trend" | Only show stocks above 20/50 MA; market trend check |
| "Volume never lies" | Volume ratio > 1.5x required for breakouts |
| "Buy breakouts from bases" | Consolidation detection (4+ weeks tight range) |
| "Cut losses quickly" | ATR% shown for position sizing; hard stops in backtester |
| "Let winners run" | Pullback-to-MA detection; trailing stops in backtester |
| "Don't fight the tape" | Market dashboard shows when to be in/out |
| "Position sizing matters" | Risk-based sizing in backtester (1% default) |
| "Never average losses" | No adding to losing positions |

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

### Backtester Output
```
📊 LIVERMORE STRATEGY BACKTEST REPORT
================================================================================

Backtest Period: 2022-03-12 to 2024-03-12

💰 PERFORMANCE SUMMARY
--------------------------------------------------------------------------------
Initial Capital:     $    100,000.00
Final Capital:       $    142,350.00
Total Return:        +42.35%
Annualized Return:   +19.28%
Max Drawdown:        $     12,450.00 (-8.74%)
Sharpe Ratio:        1.45

📈 TRADE STATISTICS
--------------------------------------------------------------------------------
Total Trades:        47
Winning Trades:      18 (38.3%)
Losing Trades:       29 (61.7%)
Profit Factor:       2.15
Average Win:         $    3,245.00
Average Loss:        $      890.00
Expectancy:          $      901.00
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
