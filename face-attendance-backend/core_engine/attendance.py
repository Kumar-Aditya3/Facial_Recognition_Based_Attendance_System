import os
import sqlite3
import threading
from datetime import datetime, timedelta
from pathlib import Path


class AttendanceManager:
    def __init__(self, db_name="attendance.db"):
        self.conn = sqlite3.connect(db_name, check_same_thread=False)
        self.db_name = db_name
        self.excel_path = os.getenv("ATTENDANCE_EXCEL_PATH", "attendance_logs.xlsx").strip()
        if not self.excel_path:
            self.excel_path = None
        self._excel_lock = threading.Lock()
        self._create_tables()

    @staticmethod
    def _attendance_row_to_dict(row):
        return {
            "id": row[0],
            "user_id": row[1],
            "timestamp": row[2],
            "confidence": round(row[3], 4),
            "is_valid": bool(row[4]),
        }

    @staticmethod
    def _fraud_row_to_dict(row):
        return {
            "id": row[0],
            "user_id": row[1],
            "alert_type": row[2],
            "timestamp": row[3],
            "details": row[4],
        }

    def _create_tables(self):
        cursor = self.conn.cursor()

        # Check if is_valid column exists, add if not
        cursor.execute("PRAGMA table_info(attendance_logs)")
        columns = [column[1] for column in cursor.fetchall()]

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS attendance_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                timestamp DATETIME,
                confidence REAL,
                is_valid INTEGER DEFAULT 1
            )
        ''')

        # Add is_valid column if it doesn't exist
        if "is_valid" not in columns:
            try:
                cursor.execute("ALTER TABLE attendance_logs ADD COLUMN is_valid INTEGER DEFAULT 1")
            except sqlite3.OperationalError:
                pass

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS fraud_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                alert_type TEXT,
                timestamp DATETIME,
                details TEXT
            )
        ''')
        self.conn.commit()

    def log_presence(self, user_id, confidence):
        """Log user attendance with fraud detection."""
        cursor = self.conn.cursor()
        now = datetime.now()

        # Check for fraud: duplicate entry within 5 minutes
        cursor.execute('''
            SELECT COUNT(*) FROM attendance_logs 
            WHERE user_id = ? AND timestamp > ? AND is_valid = 1
        ''', (user_id, (now - timedelta(minutes=5)).isoformat()))

        recent_count = cursor.fetchone()[0]
        is_valid = 1 if recent_count == 0 else 0

        # Log the attendance
        cursor.execute(
            "INSERT INTO attendance_logs (user_id, timestamp, confidence, is_valid) VALUES (?, ?, ?, ?)",
            (user_id, now.isoformat(), confidence, is_valid)
        )

        # If fraud detected, log alert
        if not is_valid:
            cursor.execute(
                "INSERT INTO fraud_alerts (user_id, alert_type, timestamp, details) VALUES (?, ?, ?, ?)",
                (user_id, "DUPLICATE_ENTRY", now.isoformat(), f"Duplicate entry within 5 minutes (confidence: {confidence})")
            )

        self.conn.commit()
        self._append_excel_log(user_id, now.isoformat(), confidence, bool(is_valid))
        return {"is_valid": bool(is_valid), "user_id": user_id, "confidence": confidence}

    def _append_excel_log(self, user_id: str, timestamp: str, confidence: float, is_valid: bool) -> None:
        if not self.excel_path:
            return
        try:
            from openpyxl import Workbook, load_workbook
        except Exception as exc:
            print(f"Excel logging unavailable (openpyxl not installed): {exc}")
            return

        path = Path(self.excel_path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

        with self._excel_lock:
            if not path.exists():
                wb = Workbook()
                ws = wb.active
                ws.title = "Attendance"
                ws.append(["timestamp", "user_id", "confidence", "is_valid"])
                wb.save(path)

            wb = load_workbook(path)
            ws = wb.active
            ws.append([timestamp, user_id, float(confidence), int(bool(is_valid))])
            wb.save(path)

    def get_attendance_today(self, user_id=None):
        """Get attendance logs for today."""
        cursor = self.conn.cursor()
        today = datetime.now().date()

        if user_id:
            cursor.execute('''
                SELECT id, user_id, timestamp, confidence, is_valid 
                FROM attendance_logs 
                WHERE user_id = ? AND DATE(timestamp) = ? AND is_valid = 1
                ORDER BY timestamp DESC
            ''', (user_id, today))
        else:
            cursor.execute('''
                SELECT id, user_id, timestamp, confidence, is_valid 
                FROM attendance_logs 
                WHERE DATE(timestamp) = ? AND is_valid = 1
                ORDER BY timestamp DESC
            ''', (today,))

        rows = cursor.fetchall()
        return [self._attendance_row_to_dict(row) for row in rows]

    def get_attendance_range(self, start_date, end_date, user_id=None):
        """Get attendance logs for a date range.

        If start_date/end_date are None, returns all records (useful for stats).
        """
        cursor = self.conn.cursor()

        # All-time
        if start_date is None and end_date is None:
            if user_id:
                cursor.execute('''
                    SELECT id, user_id, timestamp, confidence, is_valid
                    FROM attendance_logs
                    WHERE user_id = ? AND is_valid = 1
                    ORDER BY timestamp DESC
                ''', (user_id,))
            else:
                cursor.execute('''
                    SELECT id, user_id, timestamp, confidence, is_valid
                    FROM attendance_logs
                    WHERE is_valid = 1
                    ORDER BY timestamp DESC
                ''')

            rows = cursor.fetchall()
            return [self._attendance_row_to_dict(row) for row in rows]

        # Range
        if user_id:
            cursor.execute('''
                SELECT id, user_id, timestamp, confidence, is_valid
                FROM attendance_logs
                WHERE user_id = ? AND DATE(timestamp) BETWEEN ? AND ? AND is_valid = 1
                ORDER BY timestamp DESC
            ''', (user_id, start_date, end_date))
        else:
            cursor.execute('''
                SELECT id, user_id, timestamp, confidence, is_valid
                FROM attendance_logs
                WHERE DATE(timestamp) BETWEEN ? AND ? AND is_valid = 1
                ORDER BY timestamp DESC
            ''', (start_date, end_date))

        rows = cursor.fetchall()
        return [self._attendance_row_to_dict(row) for row in rows]

    def get_fraud_alerts(self, user_id=None, days=7):
        """Get fraud alerts from last N days."""
        cursor = self.conn.cursor()
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()

        if user_id:
            cursor.execute('''
                SELECT id, user_id, alert_type, timestamp, details 
                FROM fraud_alerts 
                WHERE user_id = ? AND timestamp > ?
                ORDER BY timestamp DESC
            ''', (user_id, cutoff))
        else:
            cursor.execute('''
                SELECT id, user_id, alert_type, timestamp, details 
                FROM fraud_alerts 
                WHERE timestamp > ?
                ORDER BY timestamp DESC
            ''', (cutoff,))

        rows = cursor.fetchall()
        return [self._fraud_row_to_dict(row) for row in rows]

    def get_user_stats(self, user_id):
        """Get statistics for a user."""
        cursor = self.conn.cursor()

        # Total entries
        cursor.execute("SELECT COUNT(*) FROM attendance_logs WHERE user_id = ? AND is_valid = 1", (user_id,))
        total_entries = cursor.fetchone()[0]

        # Average confidence
        cursor.execute("SELECT AVG(confidence) FROM attendance_logs WHERE user_id = ? AND is_valid = 1", (user_id,))
        avg_confidence = cursor.fetchone()[0] or 0.0

        # Today's entries
        today = datetime.now().date()
        cursor.execute("SELECT COUNT(*) FROM attendance_logs WHERE user_id = ? AND DATE(timestamp) = ? AND is_valid = 1", (user_id, today))
        today_entries = cursor.fetchone()[0]

        # Fraud alerts
        cursor.execute("SELECT COUNT(*) FROM fraud_alerts WHERE user_id = ?", (user_id,))
        fraud_count = cursor.fetchone()[0]

        return {
            "user_id": user_id,
            "total_entries": total_entries,
            "avg_confidence": round(avg_confidence, 4),
            "today_entries": today_entries,
            "fraud_alerts": fraud_count
        }

    def clear_old_logs(self, days=30):
        """Delete logs older than N days."""
        cursor = self.conn.cursor()
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        cursor.execute("DELETE FROM attendance_logs WHERE timestamp < ?", (cutoff,))
        self.conn.commit()
        return cursor.rowcount

    def close(self):
        """Close underlying SQLite connection."""
        try:
            self.conn.close()
        except Exception:
            pass
