import sqlite3
import os
from typing import Optional
from datetime import datetime

class FinanceRepository:

    def get_transactions_filtered(self, user_id: int, start_date: str = None, end_date: str = None) -> list:
        query = "SELECT * FROM transactions WHERE user_id = ?"
        params = [user_id]
        if start_date:
            query += " AND occurred_on >= ?"
            params.append(start_date)
        if end_date:
            query += " AND occurred_on <= ?"
            params.append(end_date)
        query += " ORDER BY occurred_on DESC"
        
        with self._get_connection() as conn:
            return [dict(row) for row in conn.execute(query, params).fetchall()]
    
    def __init__(self, db_path: str = "finforecast.db"):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self):
        import os
        current_dir = os.path.dirname(os.path.abspath(__file__))
        schema_path = os.path.join(current_dir, "schema.sql")
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = f.read()
        with self._get_connection() as conn:
            conn.executescript(schema)
            conn.execute("INSERT OR IGNORE INTO users (id, username) VALUES (1, 'testuser')")
            conn.execute("INSERT OR IGNORE INTO categories (user_id, name, operation_type) VALUES (1, 'Продукты', 'expense')")
            conn.execute("INSERT OR IGNORE INTO categories (user_id, name, operation_type) VALUES (1, 'Транспорт', 'expense')")
            conn.execute("INSERT OR IGNORE INTO categories (user_id, name, operation_type) VALUES (1, 'Зарплата', 'income')")

    def get_categories(self, user_id: int, operation_type: str) -> list:
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT id, name FROM categories WHERE user_id = ? AND operation_type = ?",
                (user_id, operation_type)
            ).fetchall()
            return [dict(row) for row in rows]

    def add_transaction(self, user_id: int, category_id: int, operation_type: str, 
                        amount_minor: int, currency: str, occurred_on: str, comment: str = None) -> int:
        with self._get_connection() as conn:
            cat = conn.execute("SELECT user_id, operation_type FROM categories WHERE id = ?", (category_id,)).fetchone()
            if not cat:
                raise ValueError("Категория не найдена")
            if cat["user_id"] != user_id:
                raise ValueError("Категория принадлежит другому пользователю")
            if cat["operation_type"] != operation_type:
                raise ValueError("Тип операции не совпадает с типом категории")

            cur = conn.execute(
                """INSERT INTO transactions 
                   (user_id, category_id, operation_type, amount_minor, currency, occurred_on, comment) 
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (user_id, category_id, operation_type, amount_minor, currency, occurred_on, comment)
            )
            return cur.lastrowid

    def update_transaction(self, tx_id: int, amount_minor: int, currency: str, occurred_on: str, comment: str):
        with self._get_connection() as conn:
            conn.execute(
                """UPDATE transactions 
                   SET amount_minor = ?, currency = ?, occurred_on = ?, comment = ? 
                   WHERE id = ?""",
                (amount_minor, currency, occurred_on, comment, tx_id)
            )

    def get_transactions(self, user_id: int, start_date: str = None, end_date: str = None) -> list:
        query = "SELECT * FROM transactions WHERE user_id = ?"
        params = [user_id]
        if start_date:
            query += " AND occurred_on >= ?"
            params.append(start_date)
        if end_date:
            query += " AND occurred_on <= ?"
            params.append(end_date)
        query += " ORDER BY occurred_on DESC"
        
        with self._get_connection() as conn:
            return [dict(row) for row in conn.execute(query, params).fetchall()]

    def get_monthly_summary(self, user_id: int, month: str) -> dict:
        with self._get_connection() as conn:
            rows = conn.execute(
                """SELECT operation_type, SUM(amount_minor) as total 
                   FROM transactions 
                   WHERE user_id = ? AND strftime('%Y-%m', occurred_on) = ?
                   GROUP BY operation_type""",
                (user_id, month)
            ).fetchall()
            return {row["operation_type"]: row["total"] for row in rows}
