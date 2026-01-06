def display_summary(ticker, latest_data, sr_levels, sentiment, signals):
    """
    Displays a formatted summary of the stock analysis.
    """
    print(f"--- Stock Analysis Summary for {ticker} ---")
    print(f"Timestamp: {latest_data.name.strftime('%Y-%m-%d %H:%M:%S')}\n")

    close_col = latest_data.index[latest_data.index.str.contains('Close', case=False)][0]
    vwap_col = latest_data.index[latest_data.index.str.contains('VWAP', case=False)][0]
    
    print("--- Price & Key Levels ---")
    print(f"Current Price:  ${latest_data[close_col]:.2f}")
    print(f"VWAP:           ${latest_data[vwap_col]:.2f}")
    
    support_str = ", ".join([f"${level:.2f}" for level in sr_levels.get('support', [])])
    resistance_str = ", ".join([f"${level:.2f}" for level in sr_levels.get('resistance', [])])
    print(f"Support:        {support_str}")
    print(f"Resistance:     {resistance_str}\n")

    if sentiment:
        print("--- Sentiment ---")
        sentiment_score = sentiment.get('average_sentiment', 0)
        articles_analyzed = sentiment.get('articles_analyzed', 0)
        print(f"News Sentiment: {sentiment_score:.4f} (Analyzed {articles_analyzed} articles)\n")

    rsi_col = latest_data.index[latest_data.index.str.contains('RSI', case=False)][0]
    
    rsi_val = latest_data[rsi_col]
    rsi_status = "Neutral"
    if rsi_val > 70: rsi_status = "Overbought"
    elif rsi_val < 30: rsi_status = "Oversold"

    print("--- Technical Outlook ---")
    print(f"RSI (14):       {rsi_val:.2f} ({rsi_status})\n")

    print("--- Active Signals (Last 5 Days) ---")
    if not signals.empty:
        # Check if 'price' column exists (new format), otherwise fall back to searching for 'Close' (old format compatibility)
        if 'price' in signals.columns:
             price_col = 'price'
        else:
             price_col = signals.columns[signals.columns.str.contains('Close', case=False)][0]
             
        for index, row in signals.iterrows():
            signal_type = row['signal'].upper()
            price = row[price_col]
            reason = row.get('reason', '')
            
            print(f"- {index.strftime('%Y-%m-%d %H:%M:%S')}: {signal_type} at ${price:.2f}")
            if reason:
                print(f"  Reason: {reason}")
    else:
        print("No active signals found for the analyzed period.")
    print("\n")
