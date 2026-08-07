"""
database.py
-----------
Handles all SQLite database operations for the POS & Inventory system.
Provides a singleton DatabaseManager with connection pooling and schema migrations.
"""

import sqlite3
import sys
import os
import logging
from contextlib import contextmanager
from datetime import datetime

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────
def _get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

APP_DIR = _get_app_dir()
DB_PATH = os.path.join(APP_DIR, "pos_data.db")

# ── DDL: Schema ───────────────────────────────────────────────────────────────
SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;   -- Write-Ahead Logging for better concurrency

-- ── Products ─────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS products (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL,
    category        TEXT    NOT NULL DEFAULT 'General',
    cost_price      REAL    NOT NULL CHECK(cost_price >= 0),
    selling_price   REAL    NOT NULL CHECK(selling_price >= 0),
    stock_quantity  INTEGER NOT NULL DEFAULT 0 CHECK(stock_quantity >= 0),
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now')),
    updated_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now'))
);

-- ── Sales Header ─────────────────────────────────────────────────────────────
-- One row per transaction (receipt)
CREATE TABLE IF NOT EXISTS sales (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_date       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now')),
    total_amount    REAL    NOT NULL CHECK(total_amount >= 0),
    total_cost      REAL    NOT NULL CHECK(total_cost >= 0),
    discount        REAL    NOT NULL DEFAULT 0 CHECK(discount >= 0),
    total_profit    REAL    GENERATED ALWAYS AS (total_amount - total_cost) VIRTUAL,
    customer_name   TEXT    DEFAULT 'Walk-in',
    customer_phone  TEXT    DEFAULT '',
    notes           TEXT    DEFAULT ''
);

-- ── Sale Items (Line Items) ───────────────────────────────────────────────────
-- One row per product within a sale
CREATE TABLE IF NOT EXISTS sale_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id         INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    product_id      INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    product_name    TEXT    NOT NULL,           -- snapshot: keep name even if product renamed
    quantity        INTEGER NOT NULL CHECK(quantity > 0),
    unit_price      REAL    NOT NULL CHECK(unit_price >= 0),  -- selling price at time of sale
    unit_cost       REAL    NOT NULL CHECK(unit_cost >= 0),   -- cost price at time of sale
    line_total      REAL    GENERATED ALWAYS AS (quantity * unit_price) VIRTUAL,
    line_profit     REAL    GENERATED ALWAYS AS (quantity * (unit_price - unit_cost)) VIRTUAL
);

-- ── Indexes for reporting queries ─────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_sales_date         ON sales(sale_date);
CREATE INDEX IF NOT EXISTS idx_sales_customer     ON sales(customer_name);
CREATE INDEX IF NOT EXISTS idx_sales_phone        ON sales(customer_phone);
CREATE INDEX IF NOT EXISTS idx_sale_items_sale    ON sale_items(sale_id);
CREATE INDEX IF NOT EXISTS idx_sale_items_product ON sale_items(product_id);
CREATE INDEX IF NOT EXISTS idx_products_category  ON products(category);
"""

# ── Trigger: auto-update products.updated_at ─────────────────────────────────
UPDATE_TRIGGER_SQL = """
CREATE TRIGGER IF NOT EXISTS trg_products_updated
AFTER UPDATE ON products
BEGIN
    UPDATE products SET updated_at = strftime('%Y-%m-%d %H:%M:%S', 'now')
    WHERE id = NEW.id;
END;
"""


class DatabaseManager:
    """
    Singleton database manager.
    Usage:
        db = DatabaseManager.get_instance()
        with db.connection() as conn:
            conn.execute(...)
    """

    _instance = None

    def __init__(self, db_path: str = DB_PATH):
        if DatabaseManager._instance is not None:
            raise RuntimeError("Use DatabaseManager.get_instance() instead.")
        self.db_path = db_path
        self._initialize_schema()
        logger.info(f"Database ready at: {self.db_path}")

    @classmethod
    def get_instance(cls, db_path: str = DB_PATH) -> "DatabaseManager":
        """Return the singleton instance, creating it if necessary."""
        if cls._instance is None:
            cls._instance = cls(db_path)
        return cls._instance

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _get_connection(self) -> sqlite3.Connection:
        """Create a new SQLite connection with row_factory for dict-like access."""
        conn = sqlite3.connect(self.db_path, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row   # rows accessible as dict or by index
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _initialize_schema(self):
        """Run DDL to create tables / indexes on first launch, and apply migrations."""
        # Run migrations FIRST so existing DBs get new columns before schema validation
        self._run_migrations()
        with self._get_connection() as conn:
            conn.executescript(SCHEMA_SQL)
            conn.executescript(UPDATE_TRIGGER_SQL)
        logger.info("Schema initialized.")

    def _run_migrations(self):
        """Apply schema changes for existing databases (safe to run on new DBs too)."""
        with self._get_connection() as conn:
            # Check if sales table exists yet — skip on brand new DB
            tables = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()]
            if "sales" not in tables:
                return   # new DB — schema creation will handle everything

            cols = [r[1] for r in conn.execute("PRAGMA table_info(sales)").fetchall()]
            if "discount" not in cols:
                conn.execute("ALTER TABLE sales ADD COLUMN discount REAL NOT NULL DEFAULT 0")
                logger.info("Migration applied: added discount column.")
            if "customer_phone" not in cols:
                conn.execute("ALTER TABLE sales ADD COLUMN customer_phone TEXT DEFAULT ''")
                logger.info("Migration applied: added customer_phone column.")

    # ── Public context manager ────────────────────────────────────────────────

    @contextmanager
    def connection(self):
        """
        Context manager that yields a connection and auto-commits or rolls back.
        Usage:
            with db.connection() as conn:
                conn.execute(...)
        """
        conn = self._get_connection()
        try:
            yield conn
            conn.commit()
        except Exception as exc:
            conn.rollback()
            logger.error(f"DB error — rolled back: {exc}")
            raise
        finally:
            conn.close()

    # ══════════════════════════════════════════════════════════════════════════
    # Product CRUD
    # ══════════════════════════════════════════════════════════════════════════

    def add_product(self, name: str, category: str, cost_price: float,
                    selling_price: float, stock_quantity: int,
                    product_id: int | None = None) -> int:
        """Insert a new product and return its new ID.

        The product ID can be explicitly provided for cases where the user
        wants to control the SKU/ID. If omitted, the database will assign one.
        """
        if product_id is None:
            sql = """
                INSERT INTO products (name, category, cost_price, selling_price, stock_quantity)
                VALUES (?, ?, ?, ?, ?)
            """
            params = (name.strip(), category.strip(), cost_price, selling_price, stock_quantity)
        else:
            sql = """
                INSERT INTO products (id, name, category, cost_price, selling_price, stock_quantity)
                VALUES (?, ?, ?, ?, ?, ?)
            """
            params = (product_id, name.strip(), category.strip(), cost_price, selling_price, stock_quantity)

        with self.connection() as conn:
            cur = conn.execute(sql, params)
            return cur.lastrowid

    def update_product(self, product_id: int, name: str, category: str,
                       cost_price: float, selling_price: float, stock_quantity: int) -> bool:
        """Update an existing product. Returns True if a row was changed."""
        sql = """
            UPDATE products
            SET name=?, category=?, cost_price=?, selling_price=?, stock_quantity=?
            WHERE id=?
        """
        with self.connection() as conn:
            cur = conn.execute(sql, (name.strip(), category.strip(),
                                     cost_price, selling_price, stock_quantity, product_id))
            return cur.rowcount > 0

    def delete_product(self, product_id: int) -> bool:
        """Delete a product by ID. Returns True if deleted."""
        with self.connection() as conn:
            cur = conn.execute("DELETE FROM products WHERE id=?", (product_id,))
            return cur.rowcount > 0

    def get_product(self, product_id: int) -> sqlite3.Row | None:
        """Fetch a single product by ID."""
        with self.connection() as conn:
            return conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()

    def get_all_products(self, search: str = "") -> list:
        """Return all products, optionally filtered by name/category search."""
        if search:
            like = f"%{search}%"
            sql = """SELECT * FROM products
                     WHERE name LIKE ? OR category LIKE ?
                     ORDER BY name"""
            with self.connection() as conn:
                return conn.execute(sql, (like, like)).fetchall()
        with self.connection() as conn:
            return conn.execute("SELECT * FROM products ORDER BY name").fetchall()

    def search_products(self, product_id: int | None = None,
                        name: str = "", category: str = "") -> list:
        """Return products matching the given filters.

        - If product_id is provided, returns at most one product.
        - Otherwise, filters by name and/or category using LIKE.
        """
        if product_id is not None:
            with self.connection() as conn:
                row = conn.execute(
                    "SELECT * FROM products WHERE id = ?", (product_id,)
                ).fetchone()
            return [row] if row else []

        sql = "SELECT * FROM products"
        clauses = []
        params = []
        if name:
            clauses.append("name LIKE ?")
            params.append(f"%{name}%")
        if category:
            clauses.append("category LIKE ?")
            params.append(f"%{category}%")
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY name"

        with self.connection() as conn:
            return conn.execute(sql, params).fetchall()

    def get_low_stock_products(self, threshold: int = 5) -> list:
        """Return products with stock_quantity below threshold."""
        with self.connection() as conn:
            return conn.execute(
                "SELECT * FROM products WHERE stock_quantity < ? ORDER BY stock_quantity",
                (threshold,)
            ).fetchall()

    def deduct_stock(self, product_id: int, quantity: int, conn: sqlite3.Connection):
        """
        Reduce stock for a product by quantity.
        Accepts an external connection so it can be part of a larger transaction.
        """
        conn.execute(
            "UPDATE products SET stock_quantity = stock_quantity - ? WHERE id = ?",
            (quantity, product_id)
        )

    # ══════════════════════════════════════════════════════════════════════════
    # Sales CRUD
    # ══════════════════════════════════════════════════════════════════════════

    def save_sale(self, total_amount: float, total_cost: float,
                  items: list[dict], customer_name: str = "Walk-in",
                  customer_phone: str = "", notes: str = "",
                  discount: float = 0.0) -> int:
        """
        Atomically save a complete sale (header + line items + stock deduction).
        sale_date is set explicitly from Python's local clock so it always
        matches the user's local timezone — SQLite's 'now' default uses UTC.
        """
        from datetime import datetime as _dt
        sale_date = _dt.now().strftime("%Y-%m-%d %H:%M:%S")   # local time

        sale_sql = """
            INSERT INTO sales (sale_date, total_amount, total_cost, discount,
                               customer_name, customer_phone, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        item_sql = """
            INSERT INTO sale_items (sale_id, product_id, product_name,
                                    quantity, unit_price, unit_cost)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        with self.connection() as conn:
            # 1. Insert sale header with local timestamp
            cur = conn.execute(sale_sql, (sale_date, total_amount, total_cost, discount,
                                           customer_name, customer_phone, notes))
            sale_id = cur.lastrowid

            # 2. Insert each line item + deduct stock (same transaction)
            for item in items:
                conn.execute(item_sql, (
                    sale_id,
                    item["product_id"],
                    item["product_name"],
                    item["quantity"],
                    item["unit_price"],
                    item["unit_cost"],
                ))
                self.deduct_stock(item["product_id"], item["quantity"], conn)

            return sale_id

    def get_sale_with_items(self, sale_id: int) -> tuple:
        """Return (sale_row, [item_rows]) for receipt generation."""
        with self.connection() as conn:
            sale = conn.execute("SELECT * FROM sales WHERE id=?", (sale_id,)).fetchone()
            items = conn.execute(
                "SELECT * FROM sale_items WHERE sale_id=?", (sale_id,)
            ).fetchall()
            return sale, items

    # ══════════════════════════════════════════════════════════════════════════
    # Reporting queries
    # ══════════════════════════════════════════════════════════════════════════

    def get_daily_summary(self, date: str = None) -> sqlite3.Row | None:
        """Revenue, cost, profit for a given date (YYYY-MM-DD). Defaults to today (local time)."""
        date = date or datetime.now().strftime("%Y-%m-%d")   # local time, not UTC
        sql = """
            SELECT
                COUNT(*)                        AS sale_count,
                COALESCE(SUM(total_amount), 0)  AS revenue,
                COALESCE(SUM(total_cost),   0)  AS cost,
                COALESCE(SUM(total_amount - total_cost), 0) AS profit
            FROM sales
            WHERE strftime('%Y-%m-%d', sale_date) = ?
        """
        with self.connection() as conn:
            return conn.execute(sql, (date,)).fetchone()

    def get_monthly_summary(self, year: int, month: int) -> sqlite3.Row | None:
        """Revenue, cost, profit for a given month."""
        sql = """
            SELECT
                COUNT(*)                        AS sale_count,
                COALESCE(SUM(total_amount), 0)  AS revenue,
                COALESCE(SUM(total_cost),   0)  AS cost,
                COALESCE(SUM(total_amount - total_cost), 0) AS profit
            FROM sales
            WHERE strftime('%Y', sale_date) = ?
              AND strftime('%m', sale_date) = ?
        """
        with self.connection() as conn:
            return conn.execute(sql, (str(year), f"{month:02d}")).fetchone()

    def get_all_time_summary(self) -> sqlite3.Row | None:
        """Overall KPIs for the dashboard header."""
        sql = """
            SELECT
                COUNT(*)                        AS sale_count,
                COALESCE(SUM(total_amount), 0)  AS revenue,
                COALESCE(SUM(total_cost),   0)  AS cost,
                COALESCE(SUM(total_amount - total_cost), 0) AS profit
            FROM sales
        """
        with self.connection() as conn:
            return conn.execute(sql).fetchone()

    def get_sales_by_date_range(self, start: str, end: str) -> list:
        """Return all sales rows between two dates (inclusive, YYYY-MM-DD)."""
        sql = """
            SELECT * FROM sales
            WHERE date(sale_date) BETWEEN ? AND ?
            ORDER BY sale_date DESC
        """
        with self.connection() as conn:
            return conn.execute(sql, (start, end)).fetchall()

    def get_daily_revenue_series(self, days: int = 30) -> list:
        """
        Return daily (date, revenue, profit) for the last N days.
        Used for Matplotlib charts.
        """
        sql = """
            SELECT
                date(sale_date)   AS day,
                SUM(total_amount) AS revenue,
                SUM(total_amount - total_cost) AS profit
            FROM sales
            WHERE sale_date >= date('now', ?)
            GROUP BY day
            ORDER BY day
        """
        with self.connection() as conn:
            return conn.execute(sql, (f"-{days} days",)).fetchall()

    def get_best_selling_products(self, limit: int = 10) -> list:
        """Return top N products by total quantity sold."""
        sql = """
            SELECT
                si.product_name,
                SUM(si.quantity)    AS total_qty,
                SUM(si.line_total)  AS total_revenue,
                SUM(si.quantity * (si.unit_price - si.unit_cost)) AS total_profit
            FROM sale_items si
            GROUP BY si.product_id, si.product_name
            ORDER BY total_qty DESC
            LIMIT ?
        """
        with self.connection() as conn:
            return conn.execute(sql, (limit,)).fetchall()

    def get_all_time_summary(self) -> sqlite3.Row | None:
        """Overall KPIs — uses computed profit to avoid virtual column issues."""
        sql = """
            SELECT
                COUNT(*)                        AS sale_count,
                COALESCE(SUM(total_amount), 0)  AS revenue,
                COALESCE(SUM(total_cost),   0)  AS cost,
                COALESCE(SUM(total_amount - total_cost), 0) AS profit
            FROM sales
        """
        with self.connection() as conn:
            return conn.execute(sql).fetchone()

    def get_category_sales(self) -> list:
        """Revenue and profit broken down by product category."""
        sql = """
            SELECT
                p.category,
                SUM(si.quantity)    AS total_qty,
                SUM(si.line_total)  AS total_revenue,
                SUM(si.line_profit) AS total_profit
            FROM sale_items si
            JOIN products p ON p.id = si.product_id
            GROUP BY p.category
            ORDER BY total_revenue DESC
        """
        with self.connection() as conn:
            return conn.execute(sql).fetchall()

    # ══════════════════════════════════════════════════════════════════════════
    # Customer queries
    # ══════════════════════════════════════════════════════════════════════════

    def search_customers(self, query: str) -> list:
        """
        Search customers by name or phone number.
        Includes phone-only customers (where name was stored as phone).
        """
        like = f"%{query}%"
        sql = """
            SELECT
                customer_name,
                customer_phone,
                COUNT(*)            AS visit_count,
                SUM(total_amount)   AS total_spent,
                MAX(sale_date)      AS last_visit,
                MIN(sale_date)      AS first_visit
            FROM sales
            WHERE customer_name != 'Walk-in'
              AND (customer_name  LIKE ?
                OR customer_phone LIKE ?)
            GROUP BY customer_name, customer_phone
            ORDER BY last_visit DESC
        """
        with self.connection() as conn:
            return conn.execute(sql, (like, like)).fetchall()

    def get_all_customers(self) -> list:
        """Return all non-walk-in customers (including phone-only entries)."""
        sql = """
            SELECT
                customer_name,
                customer_phone,
                COUNT(*)            AS visit_count,
                SUM(total_amount)   AS total_spent,
                MAX(sale_date)      AS last_visit,
                MIN(sale_date)      AS first_visit
            FROM sales
            WHERE customer_name != 'Walk-in'
            GROUP BY customer_name, customer_phone
            ORDER BY last_visit DESC
        """
        with self.connection() as conn:
            return conn.execute(sql).fetchall()

    def update_customer(self, old_name: str, old_phone: str, new_name: str, new_phone: str):
        """Change all existing sales records from one customer identity to another."""
        with self.connection() as conn:
            conn.execute(
                "UPDATE sales SET customer_name = ?, customer_phone = ? "
                "WHERE customer_name = ? AND customer_phone = ?",
                (new_name, new_phone, old_name, old_phone)
            )

    def merge_customers(self, source_name: str, source_phone: str, target_name: str, target_phone: str):
        """Merge a source customer into a target customer (reassign sales)."""
        with self.connection() as conn:
            conn.execute(
                "UPDATE sales SET customer_name = ?, customer_phone = ? "
                "WHERE customer_name = ? AND customer_phone = ?",
                (target_name, target_phone, source_name, source_phone)
            )

    def find_customer_by_phone(self, phone: str):
        """Find latest customer record by phone."""
        sql = """
            SELECT customer_name, customer_phone
            FROM sales
            WHERE customer_phone = ? AND customer_name != 'Walk-in'
            ORDER BY sale_date DESC
            LIMIT 1
        """
        with self.connection() as conn:
            return conn.execute(sql, (phone,)).fetchone()

    def find_customer_by_name(self, name: str):
        """Find latest customer record by name."""
        sql = """
            SELECT customer_name, customer_phone
            FROM sales
            WHERE customer_name = ? AND customer_name != 'Walk-in'
            ORDER BY sale_date DESC
            LIMIT 1
        """
        with self.connection() as conn:
            return conn.execute(sql, (name,)).fetchone()

    def get_customer_sales(self, name: str, phone: str) -> list:
        """Return all sales for a specific customer (matched by name + phone)."""
        sql = """
            SELECT * FROM sales
            WHERE customer_name  = ?
              AND customer_phone = ?
            ORDER BY sale_date DESC
        """
        with self.connection() as conn:
            return conn.execute(sql, (name, phone)).fetchall()

    def get_customer_items(self, name: str, phone: str) -> list:
        """Return all items ever bought by a customer, aggregated by product."""
        sql = """
            SELECT
                si.product_name,
                SUM(si.quantity)    AS total_qty,
                SUM(si.line_total)  AS total_spent
            FROM sale_items si
            JOIN sales s ON s.id = si.sale_id
            WHERE s.customer_name  = ?
              AND s.customer_phone = ?
            GROUP BY si.product_name
            ORDER BY total_qty DESC
        """
        with self.connection() as conn:
            return conn.execute(sql, (name, phone)).fetchall()
