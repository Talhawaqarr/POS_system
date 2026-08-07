"""
reports.py
----------
All analytics, Pandas-based reporting, and Matplotlib chart generation.
Functions return DataFrames or matplotlib Figure objects —
the GUI layer is responsible for embedding/displaying them.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.figure import Figure

from database import DatabaseManager
from models import SalesSummary, BestSellerEntry

matplotlib.use("Agg")   # Use non-interactive backend (safe for Tkinter embedding)

logger = logging.getLogger(__name__)


# ── Color palette (warm, professional) ────────────────────────────────────────
PALETTE = {
    "primary":    "#2563EB",   # blue
    "success":    "#16A34A",   # green
    "warning":    "#D97706",   # amber
    "danger":     "#DC2626",   # red
    "bg":         "#F8FAFC",   # off-white
    "text":       "#1E293B",   # slate
    "grid":       "#E2E8F0",   # light grey
    "bars":       ["#2563EB", "#16A34A", "#D97706", "#DC2626",
                   "#7C3AED", "#0891B2", "#059669", "#B45309"],
}


class ReportsManager:
    """
    Generates all reports and charts.
    All chart methods return a matplotlib.figure.Figure so the GUI
    can embed them using FigureCanvasTkAgg.
    """

    def __init__(self):
        self._db = DatabaseManager.get_instance()

    # ══════════════════════════════════════════════════════════════════════════
    # Summary KPIs
    # ══════════════════════════════════════════════════════════════════════════

    def get_today_summary(self) -> SalesSummary:
        row = self._db.get_daily_summary()
        label = datetime.now().strftime("Today (%d %b %Y)")
        if not row or row["sale_count"] == 0:
            return SalesSummary.empty(label)
        return SalesSummary.from_row(row, label)

    def get_monthly_summary(self, year: int = None, month: int = None) -> SalesSummary:
        now = datetime.now()
        year = year or now.year
        month = month or now.month
        row = self._db.get_monthly_summary(year, month)
        label = datetime(year, month, 1).strftime("%B %Y")
        if not row or row["sale_count"] == 0:
            return SalesSummary.empty(label)
        return SalesSummary.from_row(row, label)

    def get_all_time_summary(self) -> SalesSummary:
        row = self._db.get_all_time_summary()
        if not row or row["sale_count"] == 0:
            return SalesSummary.empty("All Time")
        return SalesSummary.from_row(row, "All Time")

    # ══════════════════════════════════════════════════════════════════════════
    # Pandas DataFrames (for treeviews / export)
    # ══════════════════════════════════════════════════════════════════════════

    def get_best_sellers_df(self, limit: int = 10) -> pd.DataFrame:
        """Return a DataFrame of top-selling products."""
        rows = self._db.get_best_selling_products(limit=limit)
        if not rows:
            return pd.DataFrame(columns=["Product", "Units Sold", "Revenue (PKR)", "Profit (PKR)"])

        data = [BestSellerEntry.from_row(r) for r in rows]
        df = pd.DataFrame({
            "Product":      [d.product_name for d in data],
            "Units Sold":   [d.total_qty for d in data],
            "Revenue (PKR)":  [round(d.total_revenue, 2) for d in data],
            "Profit (PKR)":   [round(d.total_profit, 2) for d in data],
        })
        return df

    def get_sales_history_df(self, days: int = 30) -> pd.DataFrame:
        """
        Return a DataFrame of individual sales for the last N days.
        Useful for detailed drilldown tables in the UI.
        """
        end = datetime.now().strftime("%Y-%m-%d")
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        rows = self._db.get_sales_by_date_range(start, end)

        if not rows:
            return pd.DataFrame(columns=["Sale #", "Date", "Customer", "Revenue (PKR)", "Profit (PKR)"])

        df = pd.DataFrame({
            "Sale #":       [r["id"] for r in rows],
            "Date":         [r["sale_date"][:16] for r in rows],  # trim seconds
            "Customer":     [r["customer_name"] for r in rows],
            "Revenue (PKR)":  [round(r["total_amount"], 2) for r in rows],
            "Profit (PKR)":   [round(r["total_profit"], 2) for r in rows],
        })
        return df

    def get_category_breakdown_df(self) -> pd.DataFrame:
        """Revenue and profit broken down by product category."""
        rows = self._db.get_category_sales()
        if not rows:
            return pd.DataFrame(columns=["Category", "Units Sold", "Revenue (PKR)", "Profit (PKR)"])

        df = pd.DataFrame({
            "Category":     [r["category"] for r in rows],
            "Units Sold":   [r["total_qty"] for r in rows],
            "Revenue (PKR)":  [round(r["total_revenue"], 2) for r in rows],
            "Profit (PKR)":   [round(r["total_profit"], 2) for r in rows],
        })
        return df

    # ══════════════════════════════════════════════════════════════════════════
    # Matplotlib Charts
    # ══════════════════════════════════════════════════════════════════════════

    def _base_figure(self, figsize=(10, 4)) -> tuple[Figure, plt.Axes]:
        """Create a styled figure + axes with consistent look."""
        fig, ax = plt.subplots(figsize=figsize, facecolor=PALETTE["bg"])
        ax.set_facecolor(PALETTE["bg"])
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(PALETTE["grid"])
        ax.spines["bottom"].set_color(PALETTE["grid"])
        ax.tick_params(colors=PALETTE["text"], labelsize=9)
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"PKR {x:,.0f}"))
        ax.grid(axis="y", color=PALETTE["grid"], linewidth=0.8, linestyle="--")
        return fig, ax

    def chart_daily_revenue(self, days: int = 30) -> Figure:
        """
        Bar chart: daily revenue and profit for the last N days.
        Revenue and Profit are drawn as grouped side-by-side bars.
        """
        rows = self._db.get_daily_revenue_series(days=days)
        fig, ax = self._base_figure(figsize=(11, 4))

        if not rows:
            ax.text(0.5, 0.5, "No sales data yet",
                    ha="center", va="center", transform=ax.transAxes,
                    fontsize=14, color=PALETTE["text"])
            ax.set_title("Daily Revenue & Profit", fontsize=13, color=PALETTE["text"], pad=12)
            return fig

        dates   = [r["day"] for r in rows]
        revenue = [r["revenue"] or 0 for r in rows]
        profit  = [r["profit"]  or 0 for r in rows]

        x     = list(range(len(dates)))
        width = 0.38

        ax.bar([i - width/2 for i in x], revenue, width=width,
               color=PALETTE["primary"], alpha=0.88, label="Revenue", zorder=3)
        ax.bar([i + width/2 for i in x], profit,  width=width,
               color=PALETTE["success"], alpha=0.88, label="Profit",  zorder=3)

        # Show every N-th label so they never overlap
        step = max(1, len(dates) // 10)
        ax.set_xticks(x)
        labels = [d[5:] if i % step == 0 else "" for i, d in enumerate(dates)]  # MM-DD
        ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8,
                           color=PALETTE["text"])
        ax.set_ylabel("PKR", fontsize=9, color=PALETTE["text"])
        ax.set_title(f"Daily Revenue & Profit — Last {len(dates)} Days",
                     fontsize=13, color=PALETTE["text"], pad=12)
        ax.legend(frameon=False, fontsize=9)
        ax.set_xlim(-0.6, len(dates) - 0.4)
        fig.tight_layout()
        return fig

    def chart_best_sellers(self, limit: int = 8) -> Figure:
        """
        Horizontal grouped bar chart — Revenue bar above Profit bar per product.
        Each product gets its own clearly separated pair of bars.
        """
        df = self.get_best_sellers_df(limit=limit)

        if df.empty:
            fig, ax = self._base_figure()
            ax.text(0.5, 0.5, "No sales data yet",
                    ha="center", va="center", transform=ax.transAxes,
                    fontsize=14, color=PALETTE["text"])
            ax.set_title("Best Selling Products", fontsize=13, color=PALETTE["text"], pad=12)
            return fig

        n      = len(df)
        height = 0.35   # bar height
        # Each product occupies 2 rows: one for Revenue, one for Profit
        # y positions: revenue at i*1.0 + height/2, profit at i*1.0 - height/2
        y_base = list(range(n))

        fig, ax = plt.subplots(figsize=(11, max(4, n * 0.9 + 1)),
                               facecolor=PALETTE["bg"])
        ax.set_facecolor(PALETTE["bg"])
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_color(PALETTE["grid"])
        ax.tick_params(colors=PALETTE["text"], labelsize=9)
        ax.grid(axis="x", color=PALETTE["grid"], linewidth=0.8, linestyle="--", zorder=0)

        rev_vals  = df["Revenue (PKR)"].tolist()
        prof_vals = df["Profit (PKR)"].tolist()
        names     = df["Product"].tolist()

        bars_rev  = ax.barh([y + height/2 for y in y_base], rev_vals,
                             height=height, color=PALETTE["primary"],
                             alpha=0.88, label="Revenue", zorder=3)
        bars_prof = ax.barh([y - height/2 for y in y_base], prof_vals,
                             height=height, color=PALETTE["success"],
                             alpha=0.88, label="Profit",  zorder=3)

        # Value labels at end of each bar
        for bar in bars_rev:
            w = bar.get_width()
            ax.text(w + max(rev_vals) * 0.01, bar.get_y() + bar.get_height() / 2,
                    f"PKR {w:,.0f}", va="center", ha="left",
                    fontsize=7.5, color=PALETTE["primary"])
        for bar in bars_prof:
            w = bar.get_width()
            ax.text(w + max(rev_vals) * 0.01, bar.get_y() + bar.get_height() / 2,
                    f"PKR {w:,.0f}", va="center", ha="left",
                    fontsize=7.5, color=PALETTE["success"])

        ax.set_yticks(y_base)
        ax.set_yticklabels(names, fontsize=9, color=PALETTE["text"])
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"PKR {v:,.0f}"))
        ax.invert_yaxis()
        ax.set_title("Best Selling Products — Revenue vs Profit",
                     fontsize=13, color=PALETTE["text"], pad=12)
        ax.legend(frameon=False, fontsize=9)
        # Extra right margin so value labels don't get clipped
        ax.set_xlim(0, max(rev_vals) * 1.25)
        fig.tight_layout()
        return fig

    def chart_category_pie(self) -> Figure:
        """Pie chart of revenue by product category."""
        df = self.get_category_breakdown_df()
        fig, ax = plt.subplots(figsize=(7, 5), facecolor=PALETTE["bg"])

        if df.empty:
            ax.text(0.5, 0.5, "No sales data yet",
                    ha="center", va="center", transform=ax.transAxes,
                    fontsize=14, color=PALETTE["text"])
            ax.set_title("Revenue by Category", fontsize=13, color=PALETTE["text"])
            ax.axis("off")
            return fig

        wedges, texts, autotexts = ax.pie(
            df["Revenue (PKR)"],
            labels=df["Category"],
            autopct="%1.1f%%",
            colors=PALETTE["bars"][:len(df)],
            startangle=90,
            pctdistance=0.82,
            wedgeprops=dict(width=0.6, edgecolor="white", linewidth=2),  # donut
        )
        for t in texts:
            t.set_fontsize(9)
            t.set_color(PALETTE["text"])
        for at in autotexts:
            at.set_fontsize(8)

        ax.set_title("Revenue by Category", fontsize=13, color=PALETTE["text"], pad=12)
        fig.tight_layout()
        return fig

    def export_sales_csv(self, path: str, days: int = 30):
        """Export the sales history to a CSV file."""
        df = self.get_sales_history_df(days=days)
        df.to_csv(path, index=False)
        logger.info(f"Sales exported to {path}")

    def export_best_sellers_csv(self, path: str):
        """Export the best-sellers table to a CSV file."""
        df = self.get_best_sellers_df(limit=100)
        df.to_csv(path, index=False)
        logger.info(f"Best sellers exported to {path}")
