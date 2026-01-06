# GEMINI.md

## Project Overview

This project is a Python-based stock analysis tool. It fetches financial data for a given stock ticker, performs technical analysis, analyzes news sentiment, and identifies unusual options activity.

**Key Technologies:**

*   **Python:** The core programming language.
*   **yfinance:** To fetch stock data from Yahoo! Finance.
*   **pandas & pandas-ta:** For data manipulation and technical analysis.
*   **scipy & numpy:** For numerical operations and scientific computing.
*   **nltk:** For natural language processing to analyze news sentiment.
*   **NewsAPI:** To fetch news articles related to the stock.

**Architecture:**

The application is now modularized for better maintainability and extensibility:

*   `main.py`: The entry point and orchestrator for the application. Handles CLI arguments and routes execution to the appropriate mode.
*   `data_fetcher.py`: Responsible for fetching external data (price data, news) from `yfinance` and `NewsAPI`.
*   `technical_analysis.py`: Contains the logic for calculating indicators (RSI, MACD, VWAP) and identifying trading signals.
*   `monitor.py`: Handles the real-time monitoring and historical simulation logic.
*   `display.py`: dedicated to formatting and printing the analysis summaries.

## Building and Running

**1. Setup:**

*   **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

*   **Set API Key:**
    You need an API key from [NewsAPI.org](https://newsapi.org/). Create a file named `.news_api_key` in the root of the project and paste your API key into it.

**2. Running the Application:**

The tool supports three main modes of operation:

**A. Standard Summary (Default):**
Provides a comprehensive analysis of the last 5 trading days, including key levels, sentiment, and recent signals.

```bash
python main.py --ticker TQQQ
```

**B. Live Monitor:**
Runs continuously, checking the stock every 5 minutes for new Buy/Sell signals based on VWAP crossovers.

```bash
python main.py --ticker TQQQ --monitor
```

**C. Simulation:**
Replays the previous trading day's data as if it were live, allowing you to verify the strategy and signal logic without waiting for market movements.

```bash
python main.py --ticker TQQQ --simulate
```

## Development Conventions

*   **API Keys:** API keys should not be hardcoded. They are managed in a separate `.news_api_key` file which should be included in `.gitignore` in a real-world scenario.
*   **Modularity:** The code is organized into specialized modules (`data_fetcher`, `technical_analysis`, etc.), ensuring separation of concerns.
*   **Error Handling:** The code includes basic `try...except` blocks to handle potential errors during API calls or data processing.
*   **Sentiment Analysis:** The application uses the VADER sentiment analysis tool from `nltk`. It includes a function to download the necessary lexicon if it's not already present.
