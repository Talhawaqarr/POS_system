"""
seed_data.py
------------
Populates the database with sample stationery & office equipment products
and a few historic sales so you can see the Reports dashboard immediately.

Run once:  python seed_data.py
"""

from database import DatabaseManager
from datetime import datetime, timedelta
import random

db = DatabaseManager.get_instance()

# ── Sample products ───────────────────────────────────────────────────────────
PRODUCTS = [
    # (name, category, cost, price, stock)
    ("A4 Copy Paper (Ream)",      "Paper",              3.50,  6.99,  85),
    ("A3 Drawing Paper",          "Paper",              4.20,  8.50,  40),
    ("Carbon Paper (Pack/10)",    "Paper",              1.80,  3.99,  22),
    ("Blue Ballpoint Pen (Box)",  "Pens & Pencils",     2.10,  4.50,  60),
    ("Black Gel Pen",             "Pens & Pencils",     0.80,  1.99,  4),   # low stock
    ("Mechanical Pencil 0.5mm",   "Pens & Pencils",     1.20,  2.75,  35),
    ("HB Pencil Set (12pc)",      "Pens & Pencils",     1.50,  3.25,  28),
    ("Red Marker Pen",            "Markers",            0.90,  2.10,  3),   # low stock
    ("Permanent Marker Black",    "Markers",            0.95,  2.25,  18),
    ("Whiteboard Marker Set",     "Markers",            3.20,  6.99,  12),
    ("Stapler (Heavy Duty)",      "Office Equipment",   8.50, 18.99,  10),
    ("Staples 26/6 (Box 5000)",   "Office Equipment",   1.10,  2.99,  30),
    ("Tape Dispenser",            "Office Equipment",   4.20,  9.50,   7),
    ("Scotch Tape (Pack 3)",      "Adhesives",          1.60,  3.75,  45),
    ("Glue Stick (XL)",           "Adhesives",          0.70,  1.75,  50),
    ("PVA Glue 500ml",            "Adhesives",          2.30,  5.50,  20),
    ("A4 Lever Arch File",        "Filing",             2.80,  6.50,  33),
    ("Expanding File Folder",     "Filing",             3.50,  7.99,  15),
    ("Clear Document Pocket A4",  "Filing",             0.25,  0.75, 200),
    ("Sticky Notes 76x76 (3pk)", "Desk Accessories",   1.90,  4.25,   2),  # low stock
    ("Desk Organiser",            "Desk Accessories",   6.00, 14.99,   8),
    ("Clipboard A4",              "Desk Accessories",   2.10,  5.25,  14),
    ("Correction Fluid 20ml",     "Correction",         0.85,  2.10,  25),
    ("Correction Tape",           "Correction",         1.05,  2.50,  30),
    ("Calculator (12-Digit)",     "Electronics",       12.00, 27.99,   9),
    ("USB Flash Drive 32GB",      "Electronics",        4.50, 12.99,  18),
    ("Printer Ink Cartridge BK",  "Electronics",       14.00, 32.99,   6),
    ("Rubber Eraser (Pack 5)",    "Pens & Pencils",     0.60,  1.50,  55),
    ("Ruler 30cm Transparent",    "Desk Accessories",   0.40,  1.25,  40),
    ("Scissor (Office Grade)",    "Office Equipment",   2.50,  5.99,  22),
]

print("Seeding products…")
product_ids = []
for args in PRODUCTS:
    pid = db.add_product(*args)
    product_ids.append(pid)
print(f"  ✔ {len(PRODUCTS)} products added.")

# ── Generate ~60 days of historic sales ──────────────────────────────────────
print("Seeding historic sales…")
random.seed(42)
sale_count = 0

for days_ago in range(59, -1, -1):
    # 0-6 sales per day (more recent = busier)
    n_sales = random.randint(0, 6 if days_ago < 14 else 3)
    sale_date = datetime.now() - timedelta(days=days_ago)

    for _ in range(n_sales):
        # Pick 1-4 random products
        n_items = random.randint(1, 4)
        chosen = random.sample(list(zip(PRODUCTS, product_ids)), min(n_items, len(PRODUCTS)))

        items = []
        total_amount = 0.0
        total_cost   = 0.0
        valid = True

        for (name, cat, cost, price, _), pid in chosen:
            qty = random.randint(1, 4)
            items.append({
                "product_id":   pid,
                "product_name": name,
                "quantity":     qty,
                "unit_price":   price,
                "unit_cost":    cost,
            })
            total_amount += qty * price
            total_cost   += qty * cost

        if not items:
            continue

        # Manually insert with backdated sale_date (bypass save_sale to avoid stock deduction)
        with db.connection() as conn:
            cur = conn.execute(
                "INSERT INTO sales (sale_date, total_amount, total_cost, customer_name) VALUES (?,?,?,?)",
                (sale_date.strftime("%Y-%m-%d %H:%M:%S"),
                 round(total_amount, 2),
                 round(total_cost, 2),
                 random.choice(["Walk-in", "Ahmed Ali", "Sara Khan", "Office Depot", "School Supply"])
                )
            )
            sale_id = cur.lastrowid
            for item in items:
                conn.execute(
                    """INSERT INTO sale_items
                       (sale_id, product_id, product_name, quantity, unit_price, unit_cost)
                       VALUES (?,?,?,?,?,?)""",
                    (sale_id, item["product_id"], item["product_name"],
                     item["quantity"], item["unit_price"], item["unit_cost"])
                )
        sale_count += 1

print(f"  ✔ {sale_count} historic sales added.")
print("\nSeed complete! Run: python main.py")
