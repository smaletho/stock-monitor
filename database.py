import sqlite3
import json
from datetime import datetime

class Database:
    def __init__(self, db_path="trading_state.db"):
        self.db_path = db_path
        self._set_up_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _set_up_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Table for active and historical positions
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS positions (
                    ticker TEXT,
                    type TEXT,
                    entry_price REAL,
                    entry_vwap REAL,
                    entry_time TEXT,
                    breakeven_triggered INTEGER,
                    is_active INTEGER,
                    is_backtest INTEGER
                )
            """)
            # Table for general state (last_processed_time, etc.)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS state (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)
            # Table for tracking daily alerts to prevent duplicates
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    alert_key TEXT PRIMARY KEY
                )
            """)
            conn.commit()

    def save_position(self, ticker, pos_dict, is_backtest=0):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Deactivate any existing active position for this ticker
            cursor.execute("UPDATE positions SET is_active = 0 WHERE ticker = ? AND is_active = 1", (ticker,))
            
            if pos_dict:
                cursor.execute("""
                    INSERT INTO positions (ticker, type, entry_price, entry_vwap, entry_time, breakeven_triggered, is_active, is_backtest)
                    VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """, (
                    ticker, 
                    pos_dict['type'], 
                    pos_dict['entry_price'], 
                    pos_dict['entry_vwap'], 
                    pos_dict['entry_time'].isoformat() if hasattr(pos_dict['entry_time'], 'isoformat') else pos_dict['entry_time'],
                    1 if pos_dict['breakeven_triggered'] else 0,
                    is_backtest
                ))
            conn.commit()

    def get_active_position(self, ticker):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT type, entry_price, entry_vwap, entry_time, breakeven_triggered FROM positions WHERE ticker = ? AND is_active = 1", (ticker,))
            row = cursor.fetchone()
            if row:
                return {
                    'type': row[0],
                    'entry_price': row[1],
                    'entry_vwap': row[2],
                    'entry_time': row[3],
                    'breakeven_triggered': bool(row[4])
                }
            return None

    def deactivate_position(self, ticker):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE positions SET is_active = 0 WHERE ticker = ? AND is_active = 1", (ticker,))
            conn.commit()

    def save_state(self, key, value):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT OR REPLACE INTO state (key, value) VALUES (?, ?)", (key, str(value)))
            conn.commit()

    def get_state(self, key):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM state WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row[0] if row else None

    def should_send_alert(self, alert_id):
        """Checks if a specific alert (e.g. 'OPEN_2025-12-27') has been sent."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM alerts WHERE alert_key = ?", (alert_id,))
            if cursor.fetchone():
                return False
            cursor.execute("INSERT INTO alerts (alert_key) VALUES (?)", (alert_id,))
            conn.commit()
            return True

    def clear_backtest_data(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM positions WHERE is_backtest = 1")
            cursor.execute("DELETE FROM state WHERE key LIKE 'backtest_%'")
            cursor.execute("DELETE FROM alerts WHERE alert_key LIKE 'backtest_%'")
            conn.commit()
