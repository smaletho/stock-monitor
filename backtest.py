import pandas as pd
from monitor import StockMonitor
from datetime import datetime, timedelta
import sys
import os
from dotenv import load_dotenv

def run_max_backtest(ticker):
    load_dotenv()
    
    # News API Key
    key = os.getenv('NEWS_API_KEY')
    if not key:
        try:
            with open('.news_api_key', 'r') as f:
                key = f.read().strip()
        except FileNotFoundError:
            pass

    if not key:
        print("Error: NewsAPI key not found.")
        return

    # Discord Credentials
    discord_token = os.getenv('BOT_TOKEN')
    discord_channel = os.getenv('DISCORD_CHANNEL_ID')

    monitor = StockMonitor(ticker, key, discord_token, discord_channel)
    print(f"--- Starting MAX Backtest for {ticker} ---")
    
    # Fetch MAX data (approx 60 trading days / 85 calendar days)
    data = monitor.fetcher.get_intraday_data(ticker, days=60)
    
    if data is None or data.empty:
        print("No data available from fetcher.")
        return
        
    unique_dates = sorted(list(set(data.index.date)))
    
    if not unique_dates:
        print("No dates found in data.")
        return
        
    # Limit to last 30 trading days
    unique_dates = unique_dates[-30:]
    
    print(f"Data Range: {unique_dates[0]} to {unique_dates[-1]}")
    print(f"Total Trading Days: {len(unique_dates)}")
    
    overall_trades = 0
    overall_pnl = 0.0
    days_with_trades = 0

    for date in unique_dates:
        date_str = date.strftime('%Y-%m-%d')
        print(f"\n" + "="*50)
        print(f" DATE: {date_str}")
        print("="*50)
        
        # Pass the pre-fetched data to avoid redundant API calls
        result = monitor.run_simulation(target_date_str=date_str, external_data=data)
        
        if result:
            overall_trades += result['trades']
            overall_pnl += result['net_pnl']
            if result['trades'] > 0:
                days_with_trades += 1

    print("\n" + "#"*50)
    print(" FINAL BACKTEST SUMMARY")
    print("#"*50)
    print(f"Ticker:         {ticker}")
    print(f"Period:         {unique_dates[0]} to {unique_dates[-1]}")
    print(f"Total Days:     {len(unique_dates)}")
    print(f"Days w/ Trades: {days_with_trades}")
    print(f"Total Trades:   {overall_trades}")
    print(f"Total Net PnL:  {overall_pnl*100:.2f}% (Option Leverage Adjusted)")
    print(f"Avg PnL/Trade:  {(overall_pnl/overall_trades*100 if overall_trades > 0 else 0):.2f}%")
    print("#"*50)

if __name__ == "__main__":
    ticker = sys.argv[1] if len(sys.argv) > 1 else "TQQQ"
    run_max_backtest(ticker)
