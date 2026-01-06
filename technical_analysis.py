import pandas as pd
import pandas_ta as ta
from scipy.signal import find_peaks
import numpy as np

class TechnicalAnalysis:
    """
    A class to perform technical analysis on price data.
    """

    def __init__(self, data):
        """
        Initializes the TechnicalAnalysis with price data.
        """
        self.data = data

    def add_indicators(self):
        """
        Adds technical indicators to the DataFrame.
        """
        if self.data is None or self.data.empty:
            return
        
        close_col = self.data.filter(like='Close').columns[0]
        high_col = self.data.filter(like='High').columns[0]
        low_col = self.data.filter(like='Low').columns[0]
        volume_col = self.data.filter(like='Volume').columns[0]

        # RSI (Length=14)
        self.data.ta.rsi(close=close_col, length=14, append=True)
        
        # Bollinger Bands (Length=20, Std Dev=2.5) - "Sniper" Settings
        self.data.ta.bbands(close=close_col, length=20, lower_std=2.5, upper_std=2.5, append=True)
        
        # ADX (Length=14) - Trend Strength Filter
        self.data.ta.adx(high=high_col, low=low_col, close=close_col, length=14, append=True)
        
        # VWAP (Anchor='D')
        self.data['date'] = self.data.index.date
        self.data.ta.vwap(high=high_col, low=low_col, close=close_col, volume=volume_col, anchor='D', append=True)

    def find_support_resistance_levels(self, distance=5, width=5):
        """
        Identifies support and resistance levels from historical price data.
        """
        if self.data is None or self.data.empty:
            return {"support": [], "resistance": []}

        highs = self.data[self.data.filter(like='High').columns[0]].values
        lows = self.data[self.data.filter(like='Low').columns[0]].values

        resistance_indices, _ = find_peaks(highs, distance=distance, width=width)
        support_indices, _ = find_peaks(-lows, distance=distance, width=width)

        resistance_levels = sorted(list(set(highs[resistance_indices])), reverse=True)
        support_levels = sorted(list(set(lows[support_indices])))

        return {"resistance": resistance_levels[:3], "support": support_levels[:3]}

    def identify_entry_signals(self):
        """
        Identifies entry signals based on 'The TQQQ Snap - Sniper' strategy.
        
        Signal: BUY CALL
        - Price <= Lower Bollinger Band (2.5 std)
        - RSI < 30
        - Price < VWAP

        Signal: BUY PUT
        - Price >= Upper Bollinger Band (2.5 std)
        - RSI > 70
        - Price > VWAP
        """
        if self.data is None or self.data.empty:
            return pd.DataFrame()

        # Identify columns dynamically
        close_col = self.data.filter(like='Close').columns[0]
        
        # Expected pandas-ta column names
        # When std is passed, pandas-ta usually treats it as a single arg if aliased, 
        # but the core function uses lower_std/upper_std.
        # If we rely on the wrapper `ta.bbands(..., std=2.5)` working, we need to know what it produces.
        # But `bbands` func def doesn't have `std`. 
        # So we MUST change the call to `std=2.5` to `lower_std=2.5, upper_std=2.5` in add_indicators.
        
        # Let's fix the call site first, then the expectation here.
        # If we fix add_indicators to use lower_std=2.5, upper_std=2.5...
        # The columns will be BBL_20_2.5_2.5
        
        rsi_col = f"RSI_14"
        lower_bb_col = f"BBL_20_2.5_2.5"
        upper_bb_col = f"BBU_20_2.5_2.5"
        vwap_col = f"VWAP_D"
        adx_col = f"ADX_14"

        # Verify columns exist (pandas-ta appends them)
        required_cols = [rsi_col, lower_bb_col, upper_bb_col, vwap_col, adx_col]
        missing_cols = [col for col in required_cols if col not in self.data.columns]
        
        if missing_cols:
            # Fallback for checking if columns might have the ticker suffix
            for req in list(missing_cols):
                found = [c for c in self.data.columns if req in c]
                if found:
                    if req == rsi_col: rsi_col = found[0]
                    if req == lower_bb_col: lower_bb_col = found[0]
                    if req == upper_bb_col: upper_bb_col = found[0]
                    if req == vwap_col: vwap_col = found[0]
                    if req == adx_col: adx_col = found[0]
                    missing_cols.remove(req)
        
        if missing_cols:
            print(f"Missing columns for analysis: {missing_cols}")
            return pd.DataFrame()

        signals = []
        
        for idx, row in self.data.iterrows():
            close_price = row[close_col]
            rsi = row[rsi_col]
            lower_bb = row[lower_bb_col]
            upper_bb = row[upper_bb_col]
            vwap = row[vwap_col]
            adx = row[adx_col]
            
            # Condition A, B, C for BUY CALL
            if (close_price <= lower_bb) and (rsi < 30) and (close_price < vwap):
                gap_pct = abs(close_price - vwap) / close_price
                signals.append({
                    'timestamp': idx,
                    'price': close_price,
                    'signal': 'buy calls',
                    'vwap': vwap,
                    'gap_pct': gap_pct,
                    'rsi': rsi,
                    'bb_val': lower_bb,
                    'adx': adx,
                    'reason': f"Price ({close_price:.2f}) <= Lower BB 2.5 ({lower_bb:.2f}) AND RSI ({rsi:.2f}) < 30 AND Price < VWAP ({vwap:.2f})"
                })
            
            # Condition A, B, C for BUY PUT
            elif (close_price >= upper_bb) and (rsi > 70) and (close_price > vwap):
                gap_pct = abs(close_price - vwap) / close_price
                signals.append({
                    'timestamp': idx,
                    'price': close_price,
                    'signal': 'buy puts',
                    'vwap': vwap,
                    'gap_pct': gap_pct,
                    'rsi': rsi,
                    'bb_val': upper_bb,
                    'adx': adx,
                    'reason': f"Price ({close_price:.2f}) >= Upper BB 2.5 ({upper_bb:.2f}) AND RSI ({rsi:.2f}) > 70 AND Price > VWAP ({vwap:.2f})"
                })

        if not signals:
            return pd.DataFrame()

        return pd.DataFrame(signals).set_index('timestamp')
