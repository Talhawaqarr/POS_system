"""
Migration script to add new tables and columns for enhanced features.
Run this once to update your database schema.
"""

import sqlite3
import sys
from pathlib import Path

def run_migrations():
    """Add returns table, settings table, and payment_method column to sales."""
    
    db_path = Path(__file__).parent / "pos_data.db"
    if not db_path.exists():
        print("Database not found at:", db_path)
        return False
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # Check if payment_method column exists in sales table
        cols = [r[1] for r in cursor.execute("PRAGMA table_info(sales)").fetchall()]
        if "payment_method" not in cols:
            print("Adding payment_method column to sales table...")
            cursor.execute("""
                ALTER TABLE sales ADD COLUMN payment_method TEXT DEFAULT 'Cash'
            """)
            print("✓ payment_method column added")
        
        # Create returns table if it doesn't exist
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS returns (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_id         INTEGER NOT NULL,
                product_name    TEXT    NOT NULL,
                quantity        INTEGER NOT NULL,
                reason          TEXT    DEFAULT '',
                refund_amount   REAL    NOT NULL DEFAULT 0,
                status          TEXT    DEFAULT 'pending',
                created_at      TEXT    DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now')),
                notes           TEXT    DEFAULT ''
            )
        """)
        print("✓ Returns table created/verified")
        
        # Create settings table if it doesn't exist
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                key             TEXT    UNIQUE NOT NULL,
                value           TEXT    NOT NULL,
                updated_at      TEXT    DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now'))
            )
        """)
        print("✓ Settings table created/verified")
        
        # Create indexes for returns
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_returns_sale ON returns(sale_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_returns_status ON returns(status)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_returns_date ON returns(created_at)
        """)
        print("✓ Indexes created")
        
        conn.commit()
        conn.close()
        print("\n✅ Migration completed successfully!")
        return True
        
    except sqlite3.Error as e:
        print(f"\n❌ Database error: {e}")
        return False
    except Exception as e:
        print(f"\n❌ Error: {e}")
        return False

if __name__ == "__main__":
    success = run_migrations()
    sys.exit(0 if success else 1)
