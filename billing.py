"""
billing.py
----------
Manages the active shopping cart, processes sales, and generates receipts.
The Cart class is the central object used by the POS UI during a transaction.
"""

import logging
from datetime import datetime
from typing import Optional
from database import DatabaseManager
from models import Product, CartItem, Sale, SaleItem
from inventory import InventoryManager

logger = logging.getLogger(__name__)


class BillingError(Exception):
    """Raised when a billing operation cannot proceed."""


class Cart:
    """
    In-memory shopping cart for the current transaction.

    Lifecycle:
        1. Add items via add_item()
        2. Review totals via properties
        3. Complete sale via checkout()
        4. Generate receipt via generate_receipt_text()
        5. Clear for next customer via clear()
    """

    def __init__(self):
        self._items: list[CartItem] = []
        self._customer_name: str = "Walk-in"
        self._customer_phone: str = ""
        self._notes: str = ""
        self._discount: float = 0.0
        self._db = DatabaseManager.get_instance()
        self._inventory = InventoryManager()

    # ── Cart state ────────────────────────────────────────────────────────────

    @property
    def items(self) -> list[CartItem]:
        return list(self._items)

    @property
    def customer_name(self) -> str:
        return self._customer_name

    @customer_name.setter
    def customer_name(self, value: str):
        self._customer_name = value.strip() or "Walk-in"

    @property
    def customer_phone(self) -> str:
        return self._customer_phone

    @customer_phone.setter
    def customer_phone(self, value: str):
        self._customer_phone = value.strip()

    @property
    def notes(self) -> str:
        return self._notes

    @notes.setter
    def notes(self, value: str):
        self._notes = value.strip()

    @property
    def discount(self) -> float:
        return self._discount

    @discount.setter
    def discount(self, value: float):
        """Set a flat PKR discount. Must be >= 0 and <= subtotal."""
        if value < 0:
            raise BillingError("Discount cannot be negative.")
        self._discount = round(value, 2)

    @property
    def is_empty(self) -> bool:
        return len(self._items) == 0

    # ── Totals ────────────────────────────────────────────────────────────────

    @property
    def subtotal(self) -> float:
        """Total revenue before discount."""
        return round(sum(ci.line_total for ci in self._items), 2)

    @property
    def grand_total(self) -> float:
        """Final amount after discount — what the customer actually pays."""
        return round(max(0.0, self.subtotal - self._discount), 2)

    @property
    def total_cost(self) -> float:
        """Total cost of goods in the cart."""
        return round(sum(ci.line_cost for ci in self._items), 2)

    @property
    def total_profit(self) -> float:
        """Gross profit after discount."""
        return round(self.grand_total - self.total_cost, 2)

    @property
    def item_count(self) -> int:
        """Total number of individual units in the cart."""
        return sum(ci.quantity for ci in self._items)

    # ── Mutation ──────────────────────────────────────────────────────────────

    def add_item(self, product: Product, quantity: int = 1):
        """
        Add a product to the cart.
        - If the product is already in the cart, increase its quantity.
        - Validates that sufficient stock is available.
        Raises BillingError on invalid input.
        """
        if quantity <= 0:
            raise BillingError("Quantity must be at least 1.")

        # Refresh product from DB to get latest stock
        fresh = self._inventory.get_product_by_id(product.id)
        if not fresh:
            raise BillingError(f"Product '{product.name}' no longer exists.")

        # Calculate total quantity already in cart
        existing_qty = self._get_existing_qty(fresh.id)
        if existing_qty + quantity > fresh.stock_quantity:
            available = fresh.stock_quantity - existing_qty
            raise BillingError(
                f"Insufficient stock for '{fresh.name}'. "
                f"Available: {available}, Requested: {quantity}."
            )

        # Merge with existing cart line or add new line
        for item in self._items:
            if item.product.id == fresh.id:
                item.quantity += quantity
                logger.debug(f"Cart: updated {fresh.name} qty to {item.quantity}")
                return

        self._items.append(CartItem(product=fresh, quantity=quantity))
        logger.debug(f"Cart: added {fresh.name} x{quantity}")

    def update_quantity(self, product_id: int, new_quantity: int):
        """Update the quantity of an existing cart line."""
        if new_quantity <= 0:
            self.remove_item(product_id)
            return

        product = self._inventory.get_product_by_id(product_id)
        if not product:
            raise BillingError("Product not found.")

        if new_quantity > product.stock_quantity:
            raise BillingError(
                f"Only {product.stock_quantity} units in stock for '{product.name}'."
            )

        for item in self._items:
            if item.product.id == product_id:
                item.quantity = new_quantity
                return

        raise BillingError("Product not in cart.")

    def remove_item(self, product_id: int):
        """Remove a product line from the cart entirely."""
        self._items = [i for i in self._items if i.product.id != product_id]
        logger.debug(f"Cart: removed product_id={product_id}")

    def clear(self):
        """Reset the cart to an empty state (after checkout or cancellation)."""
        self._items.clear()
        self._customer_name = "Walk-in"
        self._customer_phone = ""
        self._notes = ""
        self._discount = 0.0
        logger.debug("Cart cleared.")

    # ── Checkout ──────────────────────────────────────────────────────────────

    def checkout(self) -> int:
        """
        Persist the sale to the database and deduct stock.
        Returns the new sale_id.
        Raises BillingError if the cart is empty.
        """
        if self.is_empty:
            raise BillingError("Cannot checkout an empty cart.")

        # One final stock check before committing
        for item in self._items:
            fresh = self._inventory.get_product_by_id(item.product.id)
            if not fresh:
                raise BillingError(f"Product '{item.product.name}' was deleted.")
            if item.quantity > fresh.stock_quantity:
                raise BillingError(
                    f"Stock for '{fresh.name}' dropped to {fresh.stock_quantity} "
                    f"but cart has {item.quantity}. Please adjust and retry."
                )

        if self._discount > self.subtotal:
            raise BillingError(
                f"Discount (PKR {self._discount:.2f}) exceeds subtotal (PKR {self.subtotal:.2f})."
            )

        sale_id = self._db.save_sale(
            total_amount=self.grand_total,
            total_cost=self.total_cost,
            items=[ci.to_sale_dict() for ci in self._items],
            customer_name=self._customer_name,
            customer_phone=self._customer_phone,
            notes=self._notes,
            discount=self._discount,
        )
        logger.info(
            f"Sale #{sale_id} — subtotal PKR {self.subtotal:.2f}, "
            f"discount PKR {self._discount:.2f}, "
            f"total PKR {self.grand_total:.2f}, profit PKR {self.total_profit:.2f}"
        )
        return sale_id

    # ── Receipt ───────────────────────────────────────────────────────────────

    def generate_receipt_text(self, sale_id: int,
                               store_name: str = "J Corp",
                               store_address: str = "Aminpur Bazaar, Near Munna Daal Chawal",
                               store_phone: str = "0303 5954501") -> str:
        """
        Generate a formatted plain-text receipt.
        Automatically saved to a receipts/ folder with a dated filename.
        """
        sale_row, item_rows = self._db.get_sale_with_items(sale_id)
        if not sale_row:
            return "Receipt not found."

        sale = Sale.from_row(sale_row, [SaleItem.from_row(r) for r in item_rows])
        width = 48

        def line(char="-"):
            return char * width

        def center(text):
            return text.center(width)

        def row(label, value, width=width):
            gap = width - len(label) - len(value)
            return f"{label}{' ' * max(1, gap)}{value}"

        now = datetime.now().strftime("%d %b %Y  %I:%M %p")
        lines = [
            line("="),
            center(store_name),
            center(store_address),
            center(store_phone),
            line("="),
            f"  Receipt #: {sale.id:05d}",
            f"  Date     : {now}",
            f"  Customer : {sale.customer_name}",
        ]
        if sale.customer_phone:
            lines.append(f"  Phone    : {sale.customer_phone}")
        lines += [
            line(),
            f"  {'ITEM':<24} {'QTY':>4} {'PRICE':>7} {'TOTAL':>8}",
            line(),
        ]

        item_subtotal = sum(i.line_total for i in sale.items)
        for item in sale.items:
            name = item.product_name[:22]
            lines.append(
                f"  {name:<24} {item.quantity:>4} "
                f"{item.unit_price:>7.2f} {item.line_total:>8.2f}"
            )

        lines += [
            line(),
            row("  SUBTOTAL", f"PKR {item_subtotal:>10.2f}"),
        ]

        # Show discount line only if a discount was applied
        discount_applied = item_subtotal - sale.total_amount
        if discount_applied > 0.005:
            lines.append(row("  DISCOUNT", f"PKR -{discount_applied:>9.2f}"))
            lines.append(line())

        lines += [
            line("="),
            row("  TOTAL", f"PKR {sale.total_amount:>10.2f}"),
            line("="),
        ]

        if sale.notes:
            lines += [f"  Notes: {sale.notes}", line()]

        lines += [
            center("Thank you for your purchase!"),
            center("Please come again."),
            line("="),
        ]

        receipt_text = "\n".join(lines)

        # ── Auto-save receipt to receipts/YYYY-MM-DD/ folder ─────────────────
        self._auto_save_receipt(receipt_text, sale_id)

        return receipt_text

    def _auto_save_receipt(self, text: str, sale_id: int):
        """
        Automatically save the receipt as a .txt file inside:
            receipts/YYYY-MM-DD/receipt_YYYYMMDD_HHMMSS_#NNNNN.txt
        Creates the folder if it doesn't exist.
        """
        import os
        now = datetime.now()
        date_folder = now.strftime("%Y-%m-%d")
        timestamp   = now.strftime("%Y%m%d_%H%M%S")

        # Receipts folder sits next to the database file
        import sys
        base_dir = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
        folder   = os.path.join(base_dir, "receipts", date_folder)
        os.makedirs(folder, exist_ok=True)

        filename = f"receipt_{timestamp}_#{sale_id:05d}.txt"
        path = os.path.join(folder, filename)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        logger.info(f"Receipt auto-saved: {path}")

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _get_existing_qty(self, product_id: int) -> int:
        """Return quantity of a product already in the cart (0 if absent)."""
        for item in self._items:
            if item.product.id == product_id:
                return item.quantity
        return 0
