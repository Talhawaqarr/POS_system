"""
inventory.py
------------
Business logic layer for inventory management.
All UI calls go through InventoryManager — never directly to DatabaseManager.
"""

import logging
from typing import Optional
from database import DatabaseManager
from models import Product

logger = logging.getLogger(__name__)

# Alert threshold — products below this quantity are flagged
LOW_STOCK_THRESHOLD = 5


class InventoryError(Exception):
    """Raised when an inventory operation violates a business rule."""


class InventoryManager:
    """
    Facade over DatabaseManager that adds validation, business rules,
    and domain-level error handling for product management.
    """

    def __init__(self):
        self._db = DatabaseManager.get_instance()

    # ── Validation ────────────────────────────────────────────────────────────

    def _validate_product_data(self, name: str, category: str,
                                cost_price: float, selling_price: float,
                                stock_quantity: int):
        """Raise InventoryError for any invalid field values."""
        if not name or not name.strip():
            raise InventoryError("Product name cannot be empty.")
        if not category or not category.strip():
            raise InventoryError("Category cannot be empty.")
        if cost_price < 0:
            raise InventoryError("Cost price cannot be negative.")
        if selling_price < 0:
            raise InventoryError("Selling price cannot be negative.")
        if selling_price < cost_price:
            raise InventoryError(
                f"Selling price (${selling_price:.2f}) is below cost price (${cost_price:.2f}). "
                "This would result in a loss on every sale."
            )
        if stock_quantity < 0:
            raise InventoryError("Stock quantity cannot be negative.")

    # ── CRUD Operations ───────────────────────────────────────────────────────

    def add_product(self, name: str, category: str, cost_price: float,
                    selling_price: float, stock_quantity: int,
                    product_id: int | None = None) -> Product:
        """
        Validate and add a new product.
        Returns the newly created Product object.
        """
        if product_id is not None and product_id <= 0:
            raise InventoryError("Product ID must be a positive number.")

        self._validate_product_data(name, category, cost_price, selling_price, stock_quantity)

        new_id = self._db.add_product(
            name=name.strip(),
            category=category.strip(),
            cost_price=round(cost_price, 2),
            selling_price=round(selling_price, 2),
            stock_quantity=int(stock_quantity),
            product_id=product_id,
        )
        product = self.get_product_by_id(new_id)
        logger.info(f"Product added: {product}")
        return product

    def update_product(self, product_id: int, name: str, category: str,
                       cost_price: float, selling_price: float,
                       stock_quantity: int) -> Product:
        """
        Validate and update an existing product.
        Returns the updated Product object.
        """
        if not self._db.get_product(product_id):
            raise InventoryError(f"Product ID {product_id} not found.")

        self._validate_product_data(name, category, cost_price, selling_price, stock_quantity)

        self._db.update_product(
            product_id=product_id,
            name=name.strip(),
            category=category.strip(),
            cost_price=round(cost_price, 2),
            selling_price=round(selling_price, 2),
            stock_quantity=int(stock_quantity),
        )
        product = self.get_product_by_id(product_id)
        logger.info(f"Product updated: {product}")
        return product

    def delete_product(self, product_id: int) -> bool:
        """
        Delete a product by ID.
        Raises InventoryError if the product has sales history (foreign key).
        """
        if not self._db.get_product(product_id):
            raise InventoryError(f"Product ID {product_id} not found.")
        try:
            deleted = self._db.delete_product(product_id)
            if deleted:
                logger.info(f"Product ID {product_id} deleted.")
            return deleted
        except Exception as exc:
            raise InventoryError(
                "Cannot delete this product — it has associated sales history."
            ) from exc

    # ── Retrieval ─────────────────────────────────────────────────────────────

    def get_product_by_id(self, product_id: int) -> Optional[Product]:
        """Return a Product or None if not found."""
        row = self._db.get_product(product_id)
        return Product.from_row(row) if row else None

    def get_all_products(self, search: str = "") -> list[Product]:
        """Return all products, optionally filtered by a search string."""
        rows = self._db.get_all_products(search=search)
        return [Product.from_row(r) for r in rows]

    def search_products(self, product_id: str = "", name: str = "", category: str = "") -> list[Product]:
        """Search products by ID, name, and/or category."""
        pid = None
        if product_id:
            try:
                pid = int(product_id)
            except ValueError:
                return []

        rows = self._db.search_products(
            product_id=pid, name=name.strip(), category=category.strip()
        )
        return [Product.from_row(r) for r in rows]

    def get_low_stock_products(self) -> list[Product]:
        """Return products with stock below LOW_STOCK_THRESHOLD."""
        rows = self._db.get_low_stock_products(threshold=LOW_STOCK_THRESHOLD)
        return [Product.from_row(r) for r in rows]

    def get_categories(self) -> list[str]:
        """Return a sorted list of unique product categories."""
        products = self.get_all_products()
        cats = sorted({p.category for p in products})
        return cats if cats else ["General", "Stationery", "Office Equipment"]

    # ── Stock adjustment (manual correction) ─────────────────────────────────

    def adjust_stock(self, product_id: int, new_quantity: int) -> Product:
        """Directly set stock to a new absolute value (e.g., after a stock-take)."""
        product = self.get_product_by_id(product_id)
        if not product:
            raise InventoryError(f"Product ID {product_id} not found.")
        if new_quantity < 0:
            raise InventoryError("Stock quantity cannot be negative.")

        return self.update_product(
            product_id=product_id,
            name=product.name,
            category=product.category,
            cost_price=product.cost_price,
            selling_price=product.selling_price,
            stock_quantity=new_quantity,
        )

    # ── Stats ─────────────────────────────────────────────────────────────────

    def get_inventory_value(self) -> dict:
        """Return total stock value (at cost and at selling price)."""
        products = self.get_all_products()
        total_cost_value = sum(p.cost_price * p.stock_quantity for p in products)
        total_sell_value = sum(p.selling_price * p.stock_quantity for p in products)
        return {
            "total_cost_value": round(total_cost_value, 2),
            "total_sell_value": round(total_sell_value, 2),
            "potential_profit": round(total_sell_value - total_cost_value, 2),
            "product_count": len(products),
            "low_stock_count": sum(1 for p in products if p.is_low_stock),
        }
