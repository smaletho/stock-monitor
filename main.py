import argparse
import os
from dotenv import load_dotenv
from data_fetcher import DataFetcher
from technical_analysis import TechnicalAnalysis
from display import display_summary
from monitor import StockMonitor

def run_summary(ticker, news_api_key):
    """
    Runs the one-time summary analysis.
    """
    # 1. Fetch Data
    data_fetcher = DataFetcher(news_api_key)
    print(f"Fetching data for {ticker}...")
    intraday_data = data_fetcher.get_intraday_data(ticker)
    
    if intraday_data is not None and not intraday_data.empty:
        # 2. Perform Analysis
        tech_analysis = TechnicalAnalysis(intraday_data)
        tech_analysis.add_indicators()
        sr_levels = tech_analysis.find_support_resistance_levels()
        signals = tech_analysis.identify_entry_signals()
        sentiment = data_fetcher.get_news_sentiment(ticker)
        
        # 3. Display Summary
        display_summary(ticker, intraday_data.iloc[-1], sr_levels, sentiment, signals)
    else:
        print(f"Could not retrieve data for {ticker}. Exiting.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stock analysis tool.")
    parser.add_argument("--ticker", type=str, default="TQQQ", help="Stock ticker symbol to analyze.")
    parser.add_argument("--monitor", action="store_true", help="Run in live monitor mode (checks every 5 mins).")
    parser.add_argument("--simulate", action="store_true", help="Run a simulation on the previous trading day.")

    args = parser.parse_args()

    # Load environment variables from .env
    load_dotenv()
    
    # 1. News API Key (Check .env first, then legacy file)
    NEWS_API_KEY = os.getenv('NEWS_API_KEY')
    if not NEWS_API_KEY:
        try:
            with open('.news_api_key', 'r') as f:
                NEWS_API_KEY = f.read().strip()
        except FileNotFoundError:
            pass

    if not NEWS_API_KEY:
        print("Error: NewsAPI key not found. Please set NEWS_API_KEY in .env or create a '.news_api_key' file.")
        exit(1)

    # 2. Discord Credentials
    discord_token = os.getenv('BOT_TOKEN')
    discord_channel = os.getenv('DISCORD_CHANNEL_ID')

    if args.monitor:
        monitor = StockMonitor(args.ticker, NEWS_API_KEY, discord_token, discord_channel)
        monitor.run_once()
    elif args.simulate:
        monitor = StockMonitor(args.ticker, NEWS_API_KEY, discord_token, discord_channel)
        monitor.run_simulation()
    else:
        run_summary(args.ticker, NEWS_API_KEY)