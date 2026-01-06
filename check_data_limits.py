import yfinance as yf
import pandas as pd

ticker = "TQQQ"
print(f"Checking 5m data limit for {ticker}...")

# Try to fetch max period for 5m
# yfinance period="60d" is the max for 5m usually
data = yf.download(ticker, period="60d", interval="5m", progress=False)

if not data.empty:
    earliest = data.index.min()
    latest = data.index.max()
    print(f"Earliest available 5m data: {earliest}")
    print(f"Latest available 5m data: {latest}")
    print(f"Total days covered: {(latest - earliest).days}")
else:
    print("No data returned for period='60d'")
