import yfinance as yf
import pandas as pd
import numpy as np
import requests
import os
from nltk.sentiment.vader import SentimentIntensityAnalyzer
import nltk

class DataFetcher:
    def __init__(self, api_key=None):
        # Prioritize passed key, then environment, then fallback
        self.api_key = api_key or os.getenv('NEWS_API_KEY')
        self._setup_nltk()

    def _setup_nltk(self):
        """Downloads NLTK lexicon if not already present."""
        try:
            nltk.data.find('sentiment/vader_lexicon.zip')
        except LookupError:
            nltk.download('vader_lexicon', quiet=True)

    def get_intraday_data(self, ticker, days=5):
        """
        Fetches 5-minute intraday price data for the last specified number of days.

        Args:
            ticker (str): The stock ticker symbol.
            days (int): The number of days to fetch data for.

        Returns:
            pd.DataFrame: A DataFrame with the OHLCV data, or None if an error occurs.
        """
        try:
            # For monitoring, we only need recent data, but for S/R levels, more data is better.
            # We fetch 5 days for a balance.
            data = yf.download(ticker, period=f"{days}d", interval="5m", progress=False)
            if data.empty:
                print(f"No intraday data found for {ticker}.")
                return None
            
            data.columns = ['_'.join(col).strip() for col in data.columns.values]
            return data
        except Exception as e:
            print(f"Error fetching intraday data for {ticker}: {e}")
            return None

    def get_news_sentiment(self, ticker):
        """
        Fetches news for a ticker and calculates the average sentiment.

        Args:
            ticker (str): The stock ticker symbol.

        Returns:
            dict: A dictionary with sentiment scores, or None.
        """
        try:
            from nltk.sentiment.vader import SentimentIntensityAnalyzer
            sia = SentimentIntensityAnalyzer()
            
            url = f'https://newsapi.org/v2/everything?q={ticker}&apiKey={self.api_key}&pageSize=10&sortBy=publishedAt'
            response = requests.get(url)
            response.raise_for_status()
            
            articles = response.json().get('articles', [])
            if not articles:
                return None

            sentiments = []
            for article in articles:
                text = article.get('title', '') + " " + article.get('description', '')
                if text.strip():
                    sentiment = sia.polarity_scores(text)
                    sentiments.append(sentiment['compound'])
            
            if not sentiments:
                return {"articles_analyzed": 0, "average_sentiment": 0}

            return {
                "articles_analyzed": len(sentiments),
                "average_sentiment": np.mean(sentiments)
            }

        except Exception as e:
            print(f"Error fetching or analyzing news for {ticker}: {e}")
            return None
