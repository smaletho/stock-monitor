import time
import pandas as pd
import numpy as np
import requests
import json
from datetime import datetime, timedelta, time as dt_time
from data_fetcher import DataFetcher
from technical_analysis import TechnicalAnalysis
from discord_notifier import DiscordNotifier
from database import Database

class StockMonitor:
    def __init__(self, ticker, news_api_key, discord_bot_token=None, discord_channel_id=None, db_path="trading_state.db", strategy_config=None):
        self.ticker = ticker
        self.fetcher = DataFetcher(news_api_key)
        self.notifier = DiscordNotifier(discord_bot_token, discord_channel_id)
        self.db = Database(db_path)
        
        # Strategy Configuration (Defaults to TQQQ Baseline)
        self.config = strategy_config or {
            'adx_max': 30,
            'stop_loss_pct': 0.20,
            'entry_window_start': dt_time(9, 30),
            'entry_window_end': dt_time(10, 30)
        }
        
        # Position state is now managed via DB
        self.leverage = 10.0 
        
        # Trading Window Config from Strategy
        self.entry_start = self.config.get('entry_window_start', dt_time(9, 30))
        self.entry_end = self.config.get('entry_window_end', dt_time(10, 30))

    def set_entry_window(self, start_time, end_time):
        self.entry_start = start_time
        self.entry_end = end_time 

    def recommend_contract(self, signal_type):
        """
        Returns a string describing the recommended contract.
        """
        expiry_days = "5-10 days out"
        delta = "0.60 - 0.70 (ITM)"
        return (f"{self.ticker} {expiry_days} {signal_type.split(' ')[1].upper()} (Delta ~{delta})")

    def convert_data_to_et(self, data):
        """
        Converts the DataFrame index to America/New_York timezone.
        """
        if data is None or data.empty:
            return data
            
        # If naive, assume UTC first (yfinance standard)
        if data.index.tz is None:
            data.index = data.index.tz_localize('UTC')
            
        # Convert to Eastern Time
        data.index = data.index.tz_convert('America/New_York')
        return data

    def check_market_status_alerts(self, et_time, is_backtest=False):
        """
        Sends alerts for Market Open, Entry Closed, and Market Close.
        Only sends on Weekdays (Mon-Fri).
        """
        if et_time.weekday() >= 5: # 5 = Saturday, 6 = Sunday
            return

        prefix = "backtest_" if is_backtest else ""
        date_str = et_time.strftime('%Y-%m-%d')
        time_now = et_time.time()

        targets = [
            (self.entry_start, "🔔 Market Open", "The trading day has begun."),
            (self.entry_end, "⚠️ Entry Window Closed", "No new positions will be opened today."),
            (dt_time(16, 0), "🛑 Market Closed", "The trading day has ended.")
        ]

        for target_time, title, desc in targets:
            # If current time is past target time, check if we sent it
            if time_now >= target_time:
                alert_id = f"{prefix}{title.split()[1]}_{date_str}"
                if self.db.should_send_alert(alert_id):
                    color = 0x9b59b6 # Purple for status alerts
                    self.notifier.send_rich_alert(title, desc, color, is_simulation=is_backtest)

    def process_signal_event(self, sig_row, et_time, last_signal_info=None):
        """
        Validates a signal against "Sniper" rules (Time, ADX, Gap).
        Returns 'ENTRY' if valid, 'WAIT' or 'REJECTED' otherwise.
        """
        s_type = sig_row['signal']
        price = sig_row['price']
        bb_val = sig_row['bb_val']
        adx = sig_row['adx']
        gap_pct = sig_row['gap_pct']
        
        # Calculate Distance to Band for logging
        dist_to_band = abs(price - bb_val)
        
        result = "ENTRY"
        
        # 1. Time Constraint: Entry Window Only
        if not (self.entry_start <= et_time.time() <= self.entry_end):
            result = "REJECTED (Time)"
            
        # 2. ADX Filter: Trend Strength must be weak
        elif adx >= self.config.get('adx_max', 30):
            result = "REJECTED (ADX)"
            
        # 3. Minimum Profit Gap Filter (0.75%)
        elif gap_pct < 0.0075:
            result = "REJECTED (Gap)"
            
        # 4. Signal Cooldown (30 mins)
        if last_signal_info:
            last_time = pd.to_datetime(last_signal_info['time'])
            if et_time - last_time < timedelta(minutes=30) and last_signal_info['type'] == s_type:
                result = "WAIT - COOLDOWN"

        # Log Validation Check
        print(f"[CHECK] Time: {et_time.strftime('%H:%M')} ET | BB(2.5): {dist_to_band:.2f} | ADX: {adx:.2f} | Gap: {gap_pct*100:.2f}% | Action: {result}")

        return result

    def check_exit_conditions(self, row, close_col, vwap_col, et_time, position):
        """
        Checks if the current position should be closed.
        """
        current_price = row[close_col]
        current_vwap = row[vwap_col] if vwap_col in row else current_price
        
        entry_price = position['entry_price']
        entry_vwap = position['entry_vwap']
        p_type = position['type']

        # 1. Calculate PnL
        if p_type == 'CALL':
            stock_pnl_pct = (current_price - entry_price) / entry_price
        else:
            stock_pnl_pct = (entry_price - current_price) / entry_price
            
        option_pnl_pct = stock_pnl_pct * self.leverage

        # 2. Hard Stop Loss (from Config)
        stop_loss_threshold = -1 * abs(self.config.get('stop_loss_pct', 0.20))
        if option_pnl_pct <= stop_loss_threshold:
            return {'action': 'SELL', 'reason': f"Hard Stop Hit (Option PnL ~{option_pnl_pct*100:.1f}%)"}

        # 3. The Breakeven Ratchet
        gap = abs(entry_price - entry_vwap)
        
        if p_type == 'CALL':
            distance_covered = current_price - entry_price
        else:
            distance_covered = entry_price - current_price
            
        if not position['breakeven_triggered'] and distance_covered >= (0.5 * gap):
            position['breakeven_triggered'] = True
            print(f"[{et_time.strftime('%H:%M')} ET] Breakeven Ratchet Triggered!")
            # Save the updated state immediately
            self.db.save_position(self.ticker, position)
            
        if position['breakeven_triggered']:
            if option_pnl_pct < 0:
                 return {'action': 'SELL', 'reason': "Breakeven Stop Hit"}

        # 4. Profit Target (Touch VWAP)
        target_hit = False
        if p_type == 'CALL':
            if current_price >= current_vwap: target_hit = True
        else:
            if current_price <= current_vwap: target_hit = True
                
        if target_hit:
            return {'action': 'SELL', 'reason': "Target Hit (Price touched VWAP)"}

        # 5. EOD Protocol (Strict 15:45 ET Check)
        if et_time.hour == 15 and et_time.minute == 45:
            if option_pnl_pct < 0.15: # Less than 15% profit
                return {'action': 'SELL', 'reason': f"EOD Protocol (15:45 ET): Profit ({option_pnl_pct*100:.1f}%) < 15%"}
                
        return None

    def run_once(self):
        """
        Performs a single iteration of the monitor logic and exits.
        Designed for use with cron/Ofelia.
        """
        try:
            data = self.fetcher.get_intraday_data(self.ticker, days=5)
            if data is None or data.empty:
                print("No data fetched.")
                return
                
            data = self.convert_data_to_et(data)
            ta = TechnicalAnalysis(data)
            ta.add_indicators()
            
            close_col = [c for c in data.columns if 'Close' in c][0]
            vwap_col = [c for c in data.columns if 'VWAP' in c][0]
            
            last_row = data.iloc[-1]
            last_ts = data.index[-1]
            
            print(f"Running execution for {last_ts.strftime('%Y-%m-%d %H:%M:%S ET')}")
            
            # 0. Check Market Status Alerts
            self.check_market_status_alerts(last_ts)
            
            # 1. Load State
            last_processed_time = self.db.get_state(f"last_processed_{self.ticker}")
            if last_processed_time == last_ts.isoformat():
                print("Already processed this candle. Exiting.")
                return

            position = self.db.get_active_position(self.ticker)
            
            # 2. Manage Position
            if position:
                exit_signal = self.check_exit_conditions(last_row, close_col, vwap_col, last_ts, position)
                if exit_signal:
                    p_type = position['type']
                    price = last_row[close_col]
                    entry = position['entry_price']
                    pnl = ((price - entry)/entry * 100 * self.leverage) if p_type == 'CALL' else ((entry - price)/entry * 100 * self.leverage)
                    
                    title = f"🏁 EXIT SIGNAL: {exit_signal['action']} {p_type}"
                    desc = f"Closing position for **{self.ticker}**"
                    color = 0x3498db
                    fields = [
                        {"name": "Exit Price", "value": f"${price:.2f}", "inline": True},
                        {"name": "PnL %", "value": f"{pnl:+.2f}%", "inline": True},
                        {"name": "Reason", "value": exit_signal['reason'], "inline": False}
                    ]
                    self.notifier.send_rich_alert(title, desc, color, fields)
                    self.db.deactivate_position(self.ticker)
                    position = None

            # 3. Check Entries
            if not position:
                entry_signals = ta.identify_entry_signals()
                if last_ts in entry_signals.index:
                    sig = entry_signals.loc[last_ts]
                    if isinstance(sig, pd.DataFrame): sig = sig.iloc[-1]
                    
                    # Load last signal for cooldown check
                    last_sig_str = self.db.get_state(f"last_signal_{self.ticker}")
                    last_sig_info = json.loads(last_sig_str) if last_sig_str else None
                    
                    action = self.process_signal_event(sig, last_ts, last_sig_info)
                    
                    if action == "ENTRY":
                        s_type = sig['signal']
                        is_call = 'calls' in s_type
                        contract_str = self.recommend_contract(s_type)
                        
                        title = f"🚀 ENTRY SIGNAL: {'CALL' if is_call else 'PUT'}"
                        desc = f"Sniper entry triggered for **{self.ticker}**"
                        color = 0x2ecc71 if is_call else 0xe67e22
                        fields = [
                            {"name": "Price", "value": f"${last_row[close_col]:.2f}", "inline": True},
                            {"name": "Contract", "value": contract_str, "inline": True},
                            {"name": "Indicators", "value": f"RSI: {sig['rsi']:.1f} | ADX: {sig['adx']:.1f}", "inline": False}
                        ]
                        self.notifier.send_rich_alert(title, desc, color, fields)
                        
                        new_pos = {
                            'type': 'CALL' if is_call else 'PUT',
                            'entry_price': last_row[close_col],
                            'entry_vwap': last_row[vwap_col],
                            'entry_time': last_ts,
                            'breakeven_triggered': False
                        }
                        self.db.save_position(self.ticker, new_pos)
                        self.db.save_state(f"last_signal_{self.ticker}", json.dumps({'type': s_type, 'time': last_ts.isoformat()}))

            # 4. Finalize State
            self.db.save_state(f"last_processed_{self.ticker}", last_ts.isoformat())
        
        except Exception as e:
            import traceback
            error_details = traceback.format_exc()
            print(f"Monitor Execution Failed: {e}")
            print(error_details)
            
            # Truncate if necessary (Discord limit is ~4096, keeping it safe at 2000)
            if len(error_details) > 1800:
                error_details = error_details[:1800] + "...\n(Truncated)"
            
            self.notifier.send_rich_alert(
                title="⚠️ Monitor Failed",
                description=f"An error occurred during execution:\n```\n{error_details}\n```",
                color=0xe74c3c, # Red
                fields=None
            )
            # Re-raise to ensure the process exits with error code
            raise e

    def run_live_monitor(self, interval=300):
        """
        Legacy continuous loop, now just calls run_once repeatedly.
        """
        print(f"Starting live monitor loop for {self.ticker}...")
        try:
            while True:
                self.run_once()
                time.sleep(interval)
        except KeyboardInterrupt:
            print("\nMonitor stopped.")

    def run_simulation(self, target_date_str=None, external_data=None):
        """
        Simulates the strategy on historical data using the DB for verification.
        """
        # Cleanup any old backtest data first
        self.db.clear_backtest_data()

        if external_data is not None:
            data = external_data.copy()
        else:
            data = self.fetcher.get_intraday_data(self.ticker, days=60)
        
        if data is None or data.empty:
            return

        data = self.convert_data_to_et(data)

        if target_date_str:
            target_date = pd.to_datetime(target_date_str).date()
        else:
            unique_dates = sorted(list(set(data.index.date)))
            if not unique_dates: return
            target_date = unique_dates[-1]
            
        ta = TechnicalAnalysis(data)
        ta.add_indicators()
        all_entry_signals = ta.identify_entry_signals()
        
        close_col = [c for c in data.columns if 'Close' in c][0]
        vwap_col = [c for c in data.columns if 'VWAP' in c][0]
        
        day_data = data[data.index.date == target_date]
        trades = []
        
        for idx, row in day_data.iterrows():
            # Check Status Alerts
            self.check_market_status_alerts(idx, is_backtest=True)

            position = self.db.get_active_position(self.ticker)
            
            # Check Exits
            if position:
                exit_signal = self.check_exit_conditions(row, close_col, vwap_col, idx, position)
                if exit_signal:
                    pnl_val = (row[close_col] - position['entry_price']) if position['type'] == 'CALL' else (position['entry_price'] - row[close_col])
                    pnl_pct = (pnl_val / position['entry_price']) * self.leverage
                    
                    title = f"🏁 EXIT SIGNAL: {exit_signal['action']} {position['type']}"
                    desc = f"Closing position for **{self.ticker}**"
                    color = 0x3498db
                    fields = [
                        {"name": "Exit Price", "value": f"${row[close_col]:.2f}", "inline": True},
                        {"name": "PnL %", "value": f"{pnl_pct*100:+.2f}%", "inline": True},
                        {"name": "Reason", "value": exit_signal['reason'], "inline": False}
                    ]
                    self.notifier.send_rich_alert(title, desc, color, fields, is_simulation=True)
                    self.db.deactivate_position(self.ticker)
                    trades.append(pnl_pct)
                    position = None
            
            # Check Entries
            if not position:
                if idx in all_entry_signals.index:
                    sig = all_entry_signals.loc[idx]
                    if isinstance(sig, pd.DataFrame): sig = sig.iloc[-1]
                    
                    # Cooldown logic for simulation
                    last_sig_str = self.db.get_state(f"last_signal_{self.ticker}")
                    last_sig_info = json.loads(last_sig_str) if last_sig_str else None
                    
                    action = self.process_signal_event(sig, idx, last_sig_info)
                    
                    if action == "ENTRY":
                        s_type = sig['signal']
                        is_call = 'calls' in s_type
                        contract_str = self.recommend_contract(s_type)
                        
                        title = f"🚀 ENTRY SIGNAL: {'CALL' if is_call else 'PUT'}"
                        desc = f"Sniper entry triggered for **{self.ticker}**"
                        color = 0x2ecc71 if is_call else 0xe67e22
                        fields = [
                            {"name": "Price", "value": f"${row[close_col]:.2f}", "inline": True},
                            {"name": "Contract", "value": contract_str, "inline": True},
                            {"name": "Indicators", "value": f"RSI: {sig['rsi']:.1f} | ADX: {sig['adx']:.1f}", "inline": False}
                        ]
                        self.notifier.send_rich_alert(title, desc, color, fields, is_simulation=True)
                        
                        new_pos = {
                            'type': 'CALL' if is_call else 'PUT',
                            'entry_price': row[close_col],
                            'entry_vwap': row[vwap_col],
                            'entry_time': idx,
                            'breakeven_triggered': False
                        }
                        self.db.save_position(self.ticker, new_pos, is_backtest=1)
                        self.db.save_state(f"last_signal_{self.ticker}", json.dumps({'type': s_type, 'time': idx.isoformat()}))

        # Cleanup backtest data
        self.db.clear_backtest_data()
            
        return {'trades': len(trades), 'net_pnl': sum(trades) if trades else 0.0}