"""
models.py
---------
Pure Python dataclasses representing the core domain entities.
No database logic lives here — these are plain value objects used
throughout the application for type safety and IDE auto-complete.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


# ── Product ───────────────────────────────────────────────────────────────────

@dataclass
class Product:
    """Represents a single stationery / office equipment product."""
    id: int
    name: str
    category: str
    cost_price: float
    selling_price: float
    stock_quantity: int
    created_at: str = ""
    updated_at: str = ""

    # ── Computed properties ───────────────────────────────────────────────────

    @property
    def margin(self) -> float:
        """Profit margin as a percentage of selling price."""
        if self.selling_price == 0:
            return 0.0
        return ((self.selling_price - self.cost_price) / self.selling_price) * 100

    @property
    def profit_per_unit(self) -> float:
        """Absolute profit on one unit."""
        return self.selling_price - self.cost_price

    @property
    def is_low_stock(self) -> bool:
        """True if stock has dropped below the alert threshold."""
        return self.stock_quantity < 5

    @property
    def stock_value(self) -> float:
        """Total cost value of current stock."""
        return self.cost_price * self.stock_quantity

    # ── Factories ─────────────────────────────────────────────────────────────

    @classmethod
    def from_row(cls, row) -> "Product":
        """Build a Product from an sqlite3.Row object."""
        return cls(
            id=row["id"],
            name=row["name"],
            category=row["category"],
            cost_price=row["cost_price"],
            selling_price=row["selling_price"],
            stock_quantity=row["stock_quantity"],
            created_at=row["created_at"] if "created_at" in row.keys() else "",
            updated_at=row["updated_at"] if "updated_at" in row.keys() else "",
        )

    def __str__(self) -> str:
        return f"{self.name} ({self.category}) — Stock: {self.stock_quantity}"


# ── CartItem ──────────────────────────────────────────────────────────────────

@dataclass
class CartItem:
    """
    One line in the active shopping cart.
    price_override lets the cashier charge a different price for this sale
    without changing the product's default price.
    """
    product: Product
    quantity: int
    price_override: float | None = None   # set by QuickAddDialog if price changed

    @property
    def unit_price(self) -> float:
        return self.price_override if self.price_override is not None \
               else self.product.selling_price

    @unit_price.setter
    def unit_price(self, value: float):
        self.price_override = value

    @property
    def unit_cost(self) -> float:
        return self.product.cost_price

    @property
    def line_total(self) -> float:
        return self.unit_price * self.quantity

    @property
    def line_cost(self) -> float:
        return self.unit_cost * self.quantity

    @property
    def line_profit(self) -> float:
        return self.line_total - self.line_cost

    def to_sale_dict(self) -> dict:
        """Convert to the format expected by DatabaseManager.save_sale()."""
        return {
            "product_id":   self.product.id,
            "product_name": self.product.name,
            "quantity":     self.quantity,
            "unit_price":   self.unit_price,
            "unit_cost":    self.unit_cost,
        }

    def __str__(self) -> str:
        return f"{self.product.name} x{self.quantity} = ${self.line_total:.2f}"


# ── Sale ──────────────────────────────────────────────────────────────────────

@dataclass
class SaleItem:
    """Immutable snapshot of one line item in a completed sale."""
    id: int
    sale_id: int
    product_id: int
    product_name: str
    quantity: int
    unit_price: float
    unit_cost: float

    @property
    def line_total(self) -> float:
        return self.unit_price * self.quantity

    @property
    def line_profit(self) -> float:
        return (self.unit_price - self.unit_cost) * self.quantity

    @classmethod
    def from_row(cls, row) -> "SaleItem":
        return cls(
            id=row["id"],
            sale_id=row["sale_id"],
            product_id=row["product_id"],
            product_name=row["product_name"],
            quantity=row["quantity"],
            unit_price=row["unit_price"],
            unit_cost=row["unit_cost"],
        )


@dataclass
class Sale:
    """Represents a completed transaction (receipt header)."""
    id: int
    sale_date: str
    total_amount: float
    total_cost: float
    customer_name: str = "Walk-in"
    customer_phone: str = ""
    notes: str = ""
    items: list[SaleItem] = field(default_factory=list)

    @property
    def total_profit(self) -> float:
        return self.total_amount - self.total_cost

    @property
    def formatted_date(self) -> str:
        try:
            dt = datetime.strptime(self.sale_date, "%Y-%m-%d %H:%M:%S")
            return dt.strftime("%d %b %Y, %I:%M %p")
        except ValueError:
            return self.sale_date

    @classmethod
    def from_row(cls, row, items: list[SaleItem] = None) -> "Sale":
        keys = row.keys() if hasattr(row, "keys") else []
        return cls(
            id=row["id"],
            sale_date=row["sale_date"],
            total_amount=row["total_amount"],
            total_cost=row["total_cost"],
            customer_name=row["customer_name"] or "Walk-in",
            customer_phone=row["customer_phone"] if "customer_phone" in keys else "",
            notes=row["notes"] or "",
            items=items or [],
        )


# ── Summary / Report DTOs ─────────────────────────────────────────────────────

@dataclass
class SalesSummary:
    """Aggregated KPIs — used by the reports dashboard."""
    sale_count: int
    revenue: float
    cost: float
    profit: float
    period_label: str = ""

    @property
    def margin_pct(self) -> float:
        if self.revenue == 0:
            return 0.0
        return (self.profit / self.revenue) * 100

    @classmethod
    def from_row(cls, row, label: str = "") -> "SalesSummary":
        return cls(
            sale_count=row["sale_count"] or 0,
            revenue=row["revenue"] or 0.0,
            cost=row["cost"] or 0.0,
            profit=row["profit"] or 0.0,
            period_label=label,
        )

    @classmethod
    def empty(cls, label: str = "") -> "SalesSummary":
        return cls(sale_count=0, revenue=0.0, cost=0.0, profit=0.0, period_label=label)


@dataclass
class BestSellerEntry:
    """One row from the best-sellers report."""
    product_name: str
    total_qty: int
    total_revenue: float
    total_profit: float

    @classmethod
    def from_row(cls, row) -> "BestSellerEntry":
        return cls(
            product_name=row["product_name"],
            total_qty=row["total_qty"] or 0,
            total_revenue=row["total_revenue"] or 0.0,
            total_profit=row["total_profit"] or 0.0,
        )
