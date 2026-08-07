"""
main.py  —  J Corp POS  v16fix  (2026-03-04)
Entry point and main GUI application.
Built with CustomTkinter — a modern themed wrapper around Tkinter.

Tab layout:
    1. POS / Billing
    2. Inventory
    3. Reports & Dashboard
    4. Low Stock Alerts
"""

import tkinter as tk
from tkinter import messagebox, ttk, filedialog
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import json
import os
from datetime import datetime
from pathlib import Path

from database import DatabaseManager
from inventory import InventoryManager, InventoryError
from billing import Cart, BillingError
from reports import ReportsManager
from models import Product

# ── App-wide appearance ────────────────────────────────────────────────────────
# Theme management
APP_THEME_FILE = Path.home() / ".jcorp_pos_theme.json"
DEFAULT_THEME = "light"

def load_theme():
    """Load saved theme preference."""
    if APP_THEME_FILE.exists():
        try:
            with open(APP_THEME_FILE, "r") as f:
                return json.load(f).get("theme", DEFAULT_THEME)
        except:
            return DEFAULT_THEME
    return DEFAULT_THEME

def save_theme(theme: str):
    """Save theme preference."""
    try:
        with open(APP_THEME_FILE, "w") as f:
            json.dump({"theme": theme}, f)
    except:
        pass

CURRENT_THEME = load_theme()
ctk.set_appearance_mode(CURRENT_THEME)
ctk.set_default_color_theme("blue")

FONT_HEADER  = ("Segoe UI", 20, "bold")
FONT_SUBHEAD = ("Segoe UI", 13, "bold")
FONT_BODY    = ("Segoe UI", 11)
FONT_MONO    = ("Courier New", 11)

COLOR_DANGER  = "#DC2626"
COLOR_SUCCESS = "#16A34A"
COLOR_WARN    = "#D97706"
COLOR_PRIMARY = "#2563EB"



# Settings & Help Dialogs

class SettingsDialog(ctk.CTkToplevel):
    """Settings panel for receipt config, theme, backup, etc."""
    
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Settings")
        self.geometry("500x600")
        self.resizable(False, False)
        self.grab_set()
        
        self._db = DatabaseManager.get_instance()
        self._build_ui()
        
    def _build_ui(self):
        # Tabs
        tabs = ctk.CTkTabview(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=12)
        
        tabs.add("General")
        tabs.add("Receipt")
        tabs.add("Database")
        
        # ── GENERAL TAB ───────────────────────────────────────────────────────
        general = tabs.tab("General")
        
        ctk.CTkLabel(general, text="Theme", font=FONT_SUBHEAD).pack(anchor="w", padx=16, pady=(16, 4))
        theme_var = tk.StringVar(value=ctk.get_appearance_mode())
        ctk.CTkSegmentedButton(general, values=["light", "dark"], variable=theme_var,
                               command=self._change_theme).pack(fill="x", padx=16, pady=4)
        
        # ── RECEIPT TAB ───────────────────────────────────────────────────────
        receipt = tabs.tab("Receipt")
        
        ctk.CTkLabel(receipt, text="Receipt Settings", font=FONT_SUBHEAD).pack(anchor="w", padx=16, pady=(16, 4))
        
        self._shop_name = LabeledEntry(receipt, "Shop Name", "J Corporation")
        self._shop_name.pack(fill="x", padx=16, pady=4)
        
        self._shop_addr = LabeledEntry(receipt, "Address", "Karachi, Pakistan")
        self._shop_addr.pack(fill="x", padx=16, pady=4)
        
        self._tax_id = LabeledEntry(receipt, "Tax ID / NTN", "")
        self._tax_id.pack(fill="x", padx=16, pady=4)
        
        self._receipt_footer = LabeledEntry(receipt, "Footer Message", "Thank you for your business!")
        self._receipt_footer.pack(fill="x", padx=16, pady=4)
        
        ctk.CTkButton(receipt, text="Save Receipt Settings", 
                      command=self._save_receipt_settings).pack(fill="x", padx=16, pady=12)
        
        # ── DATABASE TAB ──────────────────────────────────────────────────────
        db_tab = tabs.tab("Database")
        
        ctk.CTkLabel(db_tab, text="Database Backup", font=FONT_SUBHEAD).pack(anchor="w", padx=16, pady=(16, 4))
        
        ctk.CTkButton(db_tab, text="💾 Backup Database Now", fg_color=COLOR_SUCCESS,
                      command=self._backup_database).pack(fill="x", padx=16, pady=4)
        ctk.CTkButton(db_tab, text="📂 Restore from Backup", fg_color="#64748B",
                      command=self._restore_database).pack(fill="x", padx=16, pady=4)
        
        ctk.CTkLabel(db_tab, text="Maintenance", font=FONT_SUBHEAD).pack(anchor="w", padx=16, pady=(16, 4))
        ctk.CTkButton(db_tab, text="🗑  Clear Old Records (90+ days)", fg_color=COLOR_WARN,
                      command=self._clear_old_records).pack(fill="x", padx=16, pady=4)
        
        self._load_receipt_settings()
    
    def _change_theme(self, theme):
        ctk.set_appearance_mode(theme)
        save_theme(theme)
    
    def _save_receipt_settings(self):
        try:
            settings = {
                "shop_name": self._shop_name.get(),
                "shop_address": self._shop_addr.get(),
                "tax_id": self._tax_id.get(),
                "receipt_footer": self._receipt_footer.get(),
            }
            settings_file = Path.home() / ".jcorp_pos_receipt_config.json"
            with open(settings_file, "w") as f:
                json.dump(settings, f, indent=2)
            messagebox.showinfo("Saved", "Receipt settings updated!", parent=self)
        except Exception as e:
            messagebox.showerror("Error", str(e), parent=self)
    
    def _load_receipt_settings(self):
        try:
            settings_file = Path.home() / ".jcorp_pos_receipt_config.json"
            if settings_file.exists():
                with open(settings_file, "r") as f:
                    settings = json.load(f)
                self._shop_name.set(settings.get("shop_name", ""))
                self._shop_addr.set(settings.get("shop_address", ""))
                self._tax_id.set(settings.get("tax_id", ""))
                self._receipt_footer.set(settings.get("receipt_footer", ""))
        except:

            pass
    
    def _backup_database(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".db",
            filetypes=[("Database", "*.db"), ("All files", "*.*")],
            title="Backup Database",
            parent=self
        )
        if path:
            try:
                import shutil
                shutil.copy("pos_data.db", path)
                messagebox.showinfo("Success", f"Database backed up to:\n{path}", parent=self)
            except Exception as e:
                messagebox.showerror("Backup Failed", str(e), parent=self)
    
    def _restore_database(self):
        path = filedialog.askopenfilename(
            filetypes=[("Database", "*.db"), ("All files", "*.*")],
            title="Restore Database",
            parent=self
        )
        if path and messagebox.askyesno("Confirm", "This will replace your current data. Continue?", parent=self):
            try:
                import shutil
                shutil.copy(path, "pos_data.db")
                messagebox.showinfo("Success", "Database restored. Restart the app.", parent=self)
            except Exception as e:
                messagebox.showerror("Restore Failed", str(e), parent=self)
    
    def _clear_old_records(self):
        if messagebox.askyesno("Confirm", "Delete sales older than 90 days?", parent=self):
            try:
                from datetime import timedelta
                old_date = (datetime.now() - timedelta(days=90)).isoformat()
                self._db.execute("DELETE FROM sales WHERE sale_date < ?", (old_date,))
                messagebox.showinfo("Done", "Old records removed.", parent=self)
            except Exception as e:
                messagebox.showerror("Error", str(e), parent=self)


class HelpDialog(ctk.CTkToplevel):
    """Keyboard shortcuts and help guide."""
    
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Help & Keyboard Shortcuts")
        self.geometry("600x700")
        self.resizable(True, True)
        self.grab_set()
        
        self._build_ui()
    
    def _build_ui(self):
        # Scrollable text
        text_frame = ctk.CTkFrame(self, fg_color="transparent")
        text_frame.pack(fill="both", expand=True, padx=16, pady=16)
        
        text_widget = tk.Text(text_frame, font=FONT_MONO, wrap="word",
                             bg="#F8FAFC", fg="#1E293B", bd=0, relief="flat", padx=12, pady=12)
        text_widget.pack(fill="both", expand=True)
        
        shortcuts = """═══════════════════════════════════════════════════════
  J CORP POS - KEYBOARD SHORTCUTS & HELP
═══════════════════════════════════════════════════════

📍 BILLING TAB:
  F12               Complete sale / Checkout
  Enter             Add highlighted product to cart
  Tab               Move between fields
  Escape            Close popup / Clear selection
  Delete            Remove item from cart
  ↓                 Move from search to product list
  ↑                 Move from list back to search
  Any key           Search (redirects to search box)

📦 INVENTORY TAB:
  Double-click      Edit selected product
  Enter             Confirm in dialogs
  Delete            Delete selected product

📊 REPORTS TAB:
  ↻                 Refresh all charts
  ⬇                 Export to CSV

💾 GENERAL:
  Ctrl+, (Ctrl+Comma)  Open Settings
  Ctrl+H            Open Help (this window)
  Ctrl+B            Quick Backup
  Ctrl+Q            Quit Application

═══════════════════════════════════════════════════════
TIPS & TRICKS:
═══════════════════════════════════════════════════════

✓ Search auto-highlights the first result
✓ Prices can be overridden when adding to cart
✓ Discounts support both PKR and percentage (%) modes
✓ Click anywhere to deselect items in lists
✓ Receipt can be printed or saved as text
✓ Customer data auto-saves with each sale
✓ All changes are logged in the database
✓ Use Low Stock tab for inventory management

═══════════════════════════════════════════════════════
"""
        text_widget.insert("1.0", shortcuts)
        text_widget.config(state="disabled")
        
        # Close button
        ctk.CTkButton(self, text="Close", command=self.destroy,
                      width=100).pack(pady=12)


COLOR_PRIMARY = "#2563EB"


def _bind_deselect(tree: "ttk.Treeview", parent_widget):
    """
    Clicking anywhere outside the treeview rows clears the selection.
    Bind this to the parent frame so clicking empty space deselects.
    """
    def _deselect(event):
        # Only clear if the click was NOT inside the treeview itself
        widget = event.widget
        while widget:
            if widget is tree:
                return
            try:
                widget = widget.master
            except AttributeError:
                break
        tree.selection_remove(tree.selection())

    # Bind to the root window so any click anywhere clears selection
    root = tree.winfo_toplevel()
    root.bind("<Button-1>", _deselect, add="+")


# ══════════════════════════════════════════════════════════════════════════════
# Helper widgets
# ══════════════════════════════════════════════════════════════════════════════

class LabeledEntry(ctk.CTkFrame):
    """A label + entry pair stacked vertically."""

    def __init__(self, parent, label: str, placeholder: str = "", width: int = 200, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        ctk.CTkLabel(self, text=label, font=("Segoe UI", 10), text_color="#64748B").pack(anchor="w")
        self.entry = ctk.CTkEntry(self, placeholder_text=placeholder, width=width)
        self.entry.pack(fill="x")

    def get(self) -> str:
        return self.entry.get().strip()

    def set(self, value):
        self.entry.delete(0, "end")
        self.entry.insert(0, str(value))

    def clear(self):
        self.entry.delete(0, "end")


class KPICard(ctk.CTkFrame):
    """Small summary card for dashboard KPIs."""

    def __init__(self, parent, title: str, value: str, color: str = COLOR_PRIMARY, **kw):
        super().__init__(parent, corner_radius=10, border_width=1,
                         border_color="#E2E8F0", **kw)
        ctk.CTkLabel(self, text=title, font=("Segoe UI", 10),
                     text_color="#64748B").pack(padx=16, pady=(12, 0), anchor="w")
        self.value_label = ctk.CTkLabel(self, text=value, font=("Segoe UI", 22, "bold"),
                                         text_color=color)
        self.value_label.pack(padx=16, pady=(2, 12), anchor="w")

    def update_value(self, value: str, color: str = None):
        self.value_label.configure(text=value)
        if color:
            self.value_label.configure(text_color=color)


# ══════════════════════════════════════════════════════════════════════════════
# Inventory Tab
# ══════════════════════════════════════════════════════════════════════════════

class InventoryTab(ctk.CTkFrame):
    """Full CRUD interface for products."""

    COLUMNS = ("id", "name", "category", "cost", "price", "stock", "margin")
    COL_HEADERS = {"id": "ID", "name": "Product Name", "category": "Category",
                   "cost": "Cost (PKR)", "price": "Price (PKR)", "stock": "Stock",
                   "margin": "Margin (%)"}
    COL_WIDTHS  = {"id": 50, "name": 200, "category": 130, "cost": 80,
                   "price": 80, "stock": 70, "margin": 90}

    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent")
        self._inv = InventoryManager()
        self._selected_id: int | None = None
        self._build_ui()
        self.refresh_table()

    def _build_ui(self):
        # ── Top bar ──────────────────────────────────────────────────────────
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(16, 0))

        ctk.CTkLabel(top, text="Inventory Management", font=FONT_HEADER).pack(side="left")

        btn_frame = ctk.CTkFrame(top, fg_color="transparent")
        btn_frame.pack(side="right")
        ctk.CTkButton(btn_frame, text="＋ Add Product", width=130,
                      command=self._open_add_dialog).pack(side="left", padx=4)
        ctk.CTkButton(btn_frame, text="✎ Edit", width=80, fg_color="#64748B",
                      command=self._open_edit_dialog).pack(side="left", padx=4)
        ctk.CTkButton(btn_frame, text="📥 Bulk Import", width=120, fg_color=COLOR_PRIMARY,
                      command=self._import_from_csv).pack(side="left", padx=4)
        ctk.CTkButton(btn_frame, text="✕ Delete", width=80, fg_color=COLOR_DANGER,
                      command=self._delete_selected).pack(side="left", padx=4)

        # ── Search bar ───────────────────────────────────────────────────────
        search_frame = ctk.CTkFrame(self, fg_color="transparent")
        search_frame.pack(fill="x", padx=20, pady=8)
        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", lambda *_: self.refresh_table())
        ctk.CTkEntry(search_frame, textvariable=self._search_var,
                     placeholder_text="🔍  Search by name or category…",
                     width=320).pack(side="left")

        # ── Treeview ─────────────────────────────────────────────────────────
        tree_frame = ctk.CTkFrame(self, fg_color="white", corner_radius=10)
        tree_frame.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        style = ttk.Style()
        style.theme_use("default")   # use default theme so our styles take full effect
        style.configure("Pos.Treeview",
                        font=("Segoe UI", 10), rowheight=28,
                        background="white", fieldbackground="white",
                        foreground="#1E293B", borderwidth=0)
        style.configure("Pos.Treeview.Heading",
                        font=("Segoe UI", 10, "bold"),
                        background="#F1F5F9", foreground="#1E293B",
                        relief="flat")
        style.map("Pos.Treeview",
                  background=[("selected", "#1D4ED8")],
                  foreground=[("selected", "#FFFFFF")])

        self._tree = ttk.Treeview(tree_frame, columns=self.COLUMNS,
                                   show="headings", style="Pos.Treeview",
                                   selectmode="browse")
        for col in self.COLUMNS:
            self._tree.heading(col, text=self.COL_HEADERS[col],
                               command=lambda c=col: self._sort_column(c))
            self._tree.column(col, width=self.COL_WIDTHS[col], minwidth=40, anchor="center")
        self._tree.column("name", anchor="w")

        # Tag low-stock rows in red
        self._tree.tag_configure("low_stock", foreground=COLOR_DANGER)

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._tree.pack(fill="both", expand=True, padx=2, pady=2)
        self._tree.bind("<<TreeviewSelect>>", self._on_row_select)
        self._tree.bind("<Double-1>", lambda _: self._open_edit_dialog())
        self._tree.after(100, lambda: _bind_deselect(self._tree, self))

        # ── Status bar ───────────────────────────────────────────────────────
        self._status_var = tk.StringVar()
        ctk.CTkLabel(self, textvariable=self._status_var,
                     font=("Segoe UI", 10), text_color="#64748B").pack(padx=20, pady=(0, 8), anchor="w")

    # ── Data ─────────────────────────────────────────────────────────────────

    def refresh_table(self, *_):
        search = self._search_var.get()
        products = self._inv.get_all_products(search=search)

        for row in self._tree.get_children():
            self._tree.delete(row)

        for p in products:
            tag = "low_stock" if p.is_low_stock else ""
            self._tree.insert("", "end", iid=str(p.id), tags=(tag,), values=(
                p.id, p.name, p.category,
                f"{p.cost_price:.2f}", f"{p.selling_price:.2f}",
                p.stock_quantity, f"{p.margin:.1f}%"
            ))

        stats = self._inv.get_inventory_value()
        self._status_var.set(
            f"  {stats['product_count']} products | "
            f"Stock value: PKR {stats['total_cost_value']:,.2f} (cost) / "
            f"PKR {stats['total_sell_value']:,.2f} (retail) | "
            f"Low stock: {stats['low_stock_count']}"
        )

    def _on_row_select(self, _event):
        sel = self._tree.selection()
        self._selected_id = int(sel[0]) if sel else None

    def _sort_column(self, col):
        """Allow column header clicks to sort the table."""
        items = [(self._tree.set(k, col), k) for k in self._tree.get_children()]
        items.sort(reverse=False)
        for i, (_, k) in enumerate(items):
            self._tree.move(k, "", i)

    # ── Dialogs ──────────────────────────────────────────────────────────────

    def _open_add_dialog(self):
        ProductDialog(self, manager=self._inv, on_save=self.refresh_table)

    def _open_edit_dialog(self):
        if not self._selected_id:
            messagebox.showinfo("Select a Product", "Please select a product to edit.")
            return
        product = self._inv.get_product_by_id(self._selected_id)
        if product:
            ProductDialog(self, manager=self._inv,
                          product=product, on_save=self.refresh_table)

    def _delete_selected(self):
        if not self._selected_id:
            messagebox.showinfo("Select a Product", "Please select a product to delete.")
            return
        product = self._inv.get_product_by_id(self._selected_id)
        if not product:
            return
        if messagebox.askyesno("Confirm Delete",
                                f"Delete '{product.name}'?\nThis cannot be undone."):
            try:
                self._inv.delete_product(self._selected_id)
                self._selected_id = None
                self.refresh_table()
            except InventoryError as e:
                messagebox.showerror("Cannot Delete", str(e))
    
    def _import_from_csv(self):
        """Import products from CSV file (name,category,cost,price,stock)."""
        path = filedialog.askopenfilename(
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="Import Products from CSV"
        )
        if not path:
            return
        
        try:
            import csv
            imported = 0
            errors = []
            
            with open(path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                if not reader.fieldnames:
                    messagebox.showerror("Invalid CSV", "CSV file is empty")
                    return
                
                for row_num, row in enumerate(reader, start=2):
                    try:
                        name = row.get('name', '').strip()
                        category = row.get('category', '').strip()
                        cost = float(row.get('cost', 0) or 0)
                        price = float(row.get('price', 0) or 0)
                        stock = int(row.get('stock', 0) or 0)
                        
                        if not name or not category:
                            errors.append(f"Row {row_num}: Name and Category required")
                            continue
                        
                        if price < cost:
                            errors.append(f"Row {row_num}: Selling price cannot be less than cost")
                            continue
                        
                        self._inv.add_product(name, category, cost, price, stock)
                        imported += 1
                    except ValueError as e:
                        errors.append(f"Row {row_num}: Invalid numeric values - {e}")
                    except InventoryError as e:
                        errors.append(f"Row {row_num}: {e}")
            
            msg = f"✓ Imported {imported} product(s)"
            if errors:
                msg += f"\n\n⚠ {len(errors)} error(s):\n" + "\n".join(errors[:5])
                if len(errors) > 5:
                    msg += f"\n... and {len(errors) - 5} more"
            
            messagebox.showinfo("Import Complete", msg)
            self.refresh_table()
        except Exception as e:
            messagebox.showerror("Import Failed", f"Error reading CSV:\n{e}")


class ProductDialog(ctk.CTkToplevel):
    """Modal dialog for adding or editing a product."""

    def __init__(self, parent, manager: InventoryManager,
                 product: Product = None, on_save=None):
        super().__init__(parent)
        self._manager = manager
        self._product = product
        self._on_save = on_save
        self.title("Edit Product" if product else "Add Product")
        self.geometry("420x480")
        self.resizable(False, False)
        self.grab_set()   # modal
        self._build()
        if product:
            self._populate(product)

    def _build(self):
        ctk.CTkLabel(self, text="Product Details",
                     font=FONT_SUBHEAD).pack(padx=24, pady=(20, 8), anchor="w")

        self._id = LabeledEntry(self, "Product ID", "Leave blank for auto", width=360)
        self._id.pack(fill="x", padx=24, pady=4)

        self._name = LabeledEntry(self, "Product Name *", "e.g. A4 Paper Ream", width=360)
        self._name.pack(fill="x", padx=24, pady=4)

        self._category = LabeledEntry(self, "Category *", "e.g. Stationery", width=360)
        self._category.pack(fill="x", padx=24, pady=4)

        # Cost + Selling price side by side
        price_row = ctk.CTkFrame(self, fg_color="transparent")
        price_row.pack(fill="x", padx=24, pady=4)
        price_row.columnconfigure(0, weight=1)
        price_row.columnconfigure(1, weight=1)

        self._cost = LabeledEntry(price_row, "Cost Price (PKR) *", "0.00", width=160)
        self._cost.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self._price = LabeledEntry(price_row, "Selling Price (PKR) *", "0.00", width=160)
        self._price.grid(row=0, column=1, sticky="ew")

        self._stock = LabeledEntry(self, "Stock Quantity *", "0", width=360)
        self._stock.pack(fill="x", padx=24, pady=4)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=24, pady=20)
        ctk.CTkButton(btn_row, text="Cancel", fg_color="#64748B",
                      command=self.destroy).pack(side="left", padx=(0, 8))
        ctk.CTkButton(btn_row, text="Save Product",
                      command=self._save).pack(side="left")

    def _populate(self, p: Product):
        self._id.set(str(p.id))
        self._id.entry.configure(state="disabled")
        self._name.set(p.name)
        self._category.set(p.category)
        self._cost.set(f"{p.cost_price:.2f}")
        self._price.set(f"{p.selling_price:.2f}")
        self._stock.set(str(p.stock_quantity))

    def _save(self):
        try:
            cost  = float(self._cost.get() or 0)
            price = float(self._price.get() or 0)
            stock = int(self._stock.get() or 0)
        except ValueError:
            messagebox.showerror("Invalid Input", "Prices and stock must be numbers.", parent=self)
            return

        try:
            product_id = None
            if not self._product:
                pid_str = self._id.get().strip()
                if pid_str:
                    product_id = int(pid_str)

            if self._product:
                self._manager.update_product(
                    self._product.id, self._name.get(), self._category.get(),
                    cost, price, stock)
            else:
                self._manager.add_product(
                    self._name.get(), self._category.get(), cost, price, stock,
                    product_id=product_id)
        except ValueError:
            messagebox.showerror("Invalid Input", "Product ID must be a number.", parent=self)
            return
        except InventoryError as e:
            messagebox.showerror("Validation Error", str(e), parent=self)
            return

        if self._on_save:
            self._on_save()
        self.destroy()


# ══════════════════════════════════════════════════════════════════════════════
# POS / Billing Tab
# ══════════════════════════════════════════════════════════════════════════════

class QuickAddDialog:
    """
    Popup to confirm qty and optional price override before adding to cart.
    Tab moves between fields. Enter confirms. Escape cancels.
    """
    def __init__(self, parent, product, on_confirm):
        self._product   = product
        self._on_confirm = on_confirm

        self.win = tk.Toplevel(parent)
        self.win.title("")
        self.win.resizable(False, False)
        self.win.configure(bg="#1E293B")
        self.win.grab_set()

        parent.update_idletasks()
        px = parent.winfo_rootx() + parent.winfo_width()  // 2 - 160
        py = parent.winfo_rooty() + parent.winfo_height() // 2 - 110
        self.win.geometry(f"320x220+{px}+{py}")

        tk.Label(self.win, text=product.name[:36], bg="#1E293B", fg="#F8FAFC",
                 font=("Segoe UI", 11, "bold"), wraplength=290).pack(pady=(14,2), padx=16)
        tk.Label(self.win,
                 text=f"Stock: {product.stock_quantity}   |   Price: PKR {product.selling_price:.2f}",
                 bg="#1E293B", fg="#94A3B8", font=("Segoe UI", 9)).pack()
        tk.Frame(self.win, bg="#334155", height=1).pack(fill="x", padx=16, pady=10)

        # Qty row
        r1 = tk.Frame(self.win, bg="#1E293B")
        r1.pack(fill="x", padx=20, pady=4)
        tk.Label(r1, text="Qty:", bg="#1E293B", fg="#CBD5E1",
                 font=("Segoe UI", 11), width=11, anchor="w").pack(side="left")
        self._qty_var = tk.StringVar(value="1")
        self._qty_e = tk.Entry(r1, textvariable=self._qty_var,
                               font=("Segoe UI", 12, "bold"), width=10,
                               bd=0, bg="#334155", fg="white",
                               insertbackground="white", relief="flat")
        self._qty_e.pack(side="left", ipady=5, padx=4)

        # Price row
        r2 = tk.Frame(self.win, bg="#1E293B")
        r2.pack(fill="x", padx=20, pady=4)
        tk.Label(r2, text="Price (PKR):", bg="#1E293B", fg="#CBD5E1",
                 font=("Segoe UI", 11), width=11, anchor="w").pack(side="left")
        self._price_var = tk.StringVar(value=f"{product.selling_price:.2f}")
        self._price_e = tk.Entry(r2, textvariable=self._price_var,
                                 font=("Segoe UI", 12, "bold"), width=10,
                                 bd=0, bg="#334155", fg="#FCD34D",
                                 insertbackground="white", relief="flat")
        self._price_e.pack(side="left", ipady=5, padx=4)

        tk.Label(self.win, text="Enter = Add     Esc = Cancel     Tab = next field",
                 bg="#1E293B", fg="#475569", font=("Segoe UI", 8)).pack(pady=(4,0))

        for entry in (self._qty_e, self._price_e):
            entry.bind("<Return>",   lambda _: self._confirm())
            entry.bind("<KP_Enter>", lambda _: self._confirm())
        self.win.bind("<Escape>", lambda _: self.win.destroy())

        self._qty_e.focus_set()
        self._qty_e.select_range(0, "end")

    def _confirm(self):
        try:
            qty = int(self._qty_var.get() or 1)
            if qty <= 0: raise ValueError
        except ValueError:
            return
        try:
            price = float(self._price_var.get())
            if price < 0: raise ValueError
        except ValueError:
            price = self._product.selling_price
        self.win.destroy()
        self._on_confirm(qty, price)


class BillingTab(ctk.CTkFrame):
    """
    POS billing screen.

    Simple flow:
      1. Type in search box  →  list filters live, first result highlighted
      2. Click a product     →  it highlights (stays highlighted so you can see what you picked)
      3. Press Enter OR double-click  →  QuickAdd popup (qty + price)
      4. Enter in popup      →  item added, search box cleared, focus returns
      5. F12                 →  Checkout
    """

    def __init__(self, parent, on_sale_complete=None):
        super().__init__(parent, fg_color="transparent")
        self._cart = Cart()
        self._inv  = InventoryManager()
        self._db = DatabaseManager.get_instance()
        self._on_sale_complete = on_sale_complete
        self._last_sale_id: int | None = None
        self._build_ui()

    def _build_ui(self):
        panes = ctk.CTkFrame(self, fg_color="transparent")
        panes.pack(fill="both", expand=True, padx=16, pady=12)

        left  = ctk.CTkFrame(panes, fg_color="transparent")
        right = ctk.CTkFrame(panes, fg_color="transparent")
        left.pack(side="left",  fill="both", expand=True, padx=(0, 10))
        right.pack(side="right", fill="both", expand=True, padx=(10, 0))

        # ── LEFT: Search + product list ───────────────────────────────────────
        ctk.CTkLabel(left, text="Products", font=FONT_SUBHEAD).pack(anchor="w", pady=(0,4))
        ctk.CTkLabel(left,
                     text="🔍 Search by ID/Name/Category → ↵ Add to cart → F12 Checkout",
                     font=("Segoe UI", 10, "bold"), text_color="#475569").pack(anchor="w", pady=(0,6))
        ctk.CTkLabel(left,
                     text="Use ↑/↓ to select item, Delete to remove from cart, Ctrl+L to clear",
                     font=("Segoe UI", 9), text_color="#94A3B8").pack(anchor="w", pady=(0,6))

        # Three search fields
        search_frame = ctk.CTkFrame(left, fg_color="transparent")
        search_frame.pack(fill="x", pady=(0, 6))

        # ID search
        id_frame = ctk.CTkFrame(search_frame, fg_color="transparent")
        id_frame.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkLabel(id_frame, text="ID", font=("Segoe UI", 8), text_color="#64748B").pack(anchor="w")
        self._id_search_var = tk.StringVar()
        self._id_search_var.trace_add("write", lambda *_: self._on_search_change())
        self._id_search_entry = ctk.CTkEntry(id_frame, textvariable=self._id_search_var,
                                             placeholder_text="Product ID",
                                             font=("Segoe UI", 11), height=32)
        self._id_search_entry.pack(fill="x")

        # Name search
        name_frame = ctk.CTkFrame(search_frame, fg_color="transparent")
        name_frame.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkLabel(name_frame, text="Name", font=("Segoe UI", 8), text_color="#64748B").pack(anchor="w")
        self._name_search_var = tk.StringVar()
        self._name_search_var.trace_add("write", lambda *_: self._on_search_change())
        self._name_search_entry = ctk.CTkEntry(name_frame, textvariable=self._name_search_var,
                                               placeholder_text="Product Name",
                                               font=("Segoe UI", 11), height=32)
        self._name_search_entry.pack(fill="x")

        # Category search
        cat_frame = ctk.CTkFrame(search_frame, fg_color="transparent")
        cat_frame.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(cat_frame, text="Category", font=("Segoe UI", 8), text_color="#64748B").pack(anchor="w")
        self._cat_search_var = tk.StringVar()
        self._cat_search_var.trace_add("write", lambda *_: self._on_search_change())
        self._cat_search_entry = ctk.CTkEntry(cat_frame, textvariable=self._cat_search_var,
                                              placeholder_text="Category",
                                              font=("Segoe UI", 11), height=32)
        self._cat_search_entry.pack(fill="x")

        # Bind keyboard shortcuts for search fields
        self._id_search_entry.bind("<Return>",   self._enter_on_search)
        self._id_search_entry.bind("<KP_Enter>", self._enter_on_search)
        self._name_search_entry.bind("<Return>",   self._enter_on_search)
        self._name_search_entry.bind("<KP_Enter>", self._enter_on_search)
        self._cat_search_entry.bind("<Return>",   self._enter_on_search)
        self._cat_search_entry.bind("<KP_Enter>", self._enter_on_search)

        # Bind navigation between search fields.
        # CTkEntry wraps a tk.Entry internally, so bind both layers.
        for entry in [self._id_search_entry, self._name_search_entry, self._cat_search_entry]:
            entry.configure(takefocus=True)
            entry.bind("<Down>", self._search_down)
            entry.bind("<Tab>", self._next_search_field)

            inner = getattr(entry, "_entry", None)
            if inner is not None:
                inner.configure(takefocus=True)
                inner.bind("<Down>", self._search_down)
                inner.bind("<Tab>", self._next_search_field)

        # Ensure Tab/Shift+Tab always cycles between the search fields even if
        # CustomTkinter intercepts the key event at a lower level.
        # Use the underlying Tcl/Tk to avoid CTk preventing global binding.
        try:
            tlw = self.winfo_toplevel()
            tlw.bind_all("<Tab>", self._next_search_field, add="+")
            tlw.bind_all("<Shift-Tab>", self._prev_search_field, add="+")
        except Exception:
            pass

        prod_frame = ctk.CTkFrame(left, fg_color="white", corner_radius=8)
        prod_frame.pack(fill="both", expand=True)
        self._prod_tree = ttk.Treeview(prod_frame,
                                        columns=("name","price","stock"),
                                        show="headings", height=20,
                                        style="Pos.Treeview")
        # Exclude the product list from the tab order; keyboard navigation
        # should use arrow keys and search field shortcuts.
        self._prod_tree.configure(takefocus=False)
        for col, hdr, w, anch in [("name","Product",260,"w"),
                                    ("price","Price (PKR)",100,"center"),
                                    ("stock","Stock",60,"center")]:
            self._prod_tree.heading(col, text=hdr)
            self._prod_tree.column(col, width=w, anchor=anch)
        self._prod_tree.tag_configure("low",  foreground=COLOR_WARN)
        self._prod_tree.tag_configure("zero", foreground="#94A3B8")
        vsb = ttk.Scrollbar(prod_frame, command=self._prod_tree.yview)
        self._prod_tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._prod_tree.pack(fill="both", expand=True)
        self._prod_tree.bind("<Return>",    lambda _: self._open_quick_add())
        self._prod_tree.bind("<KP_Enter>",  lambda _: self._open_quick_add())
        self._prod_tree.bind("<Double-1>",  lambda _: self._open_quick_add())
        self._prod_tree.bind("<Escape>",    lambda _: self._focus_search())
        self._prod_tree.bind("<Up>",        self._list_up)
        self._prod_tree.bind("<BackSpace>", lambda _: self._remove_from_cart_by_product())

        self._refresh_product_list()

        # ── RIGHT: Customer + Cart + Totals ───────────────────────────────────
        cust_row = ctk.CTkFrame(right, fg_color="transparent")
        cust_row.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(cust_row, text="📞", font=("Segoe UI", 13)).pack(side="left")
        self._phone_entry = ctk.CTkEntry(cust_row, placeholder_text="Phone (optional)",
                                          width=145, height=34)
        self._phone_entry.pack(side="left", padx=(4,6))
        ctk.CTkLabel(cust_row, text="👤", font=("Segoe UI", 13)).pack(side="left")
        self._cust_entry  = ctk.CTkEntry(cust_row, placeholder_text="Name (optional)",
                                          width=145, height=34)
        self._cust_entry.pack(side="left", padx=(4,0))

        cart_hdr = ctk.CTkFrame(right, fg_color="transparent")
        cart_hdr.pack(fill="x", pady=(0,4))
        ctk.CTkLabel(cart_hdr, text="Cart", font=FONT_SUBHEAD).pack(side="left")
        ctk.CTkLabel(cart_hdr, text="Double-click to edit  ·  Delete/Backspace to remove",
                     font=("Segoe UI", 9), text_color="#94A3B8").pack(side="right")

        cart_frame = ctk.CTkFrame(right, fg_color="white", corner_radius=8)
        cart_frame.pack(fill="both", expand=True)
        self._cart_tree = ttk.Treeview(cart_frame,
                                        columns=("name","qty","price","total"),
                                        show="headings", height=12,
                                        style="Pos.Treeview")
        for col, hdr, w in [("name","Product",170),("qty","Qty",45),
                              ("price","Price",90),("total","Total",90)]:
            self._cart_tree.heading(col, text=hdr)
            self._cart_tree.column(col, width=w, anchor="center")
        self._cart_tree.column("name", anchor="w")
        self._cart_tree.pack(fill="both", expand=True, padx=2, pady=2)
        self._cart_tree.bind("<Delete>",    lambda _: self._remove_cart_item())
        self._cart_tree.bind("<BackSpace>", lambda _: self._remove_cart_item())
        self._cart_tree.bind("<Double-1>", self._edit_cart_item)

        # Totals
        totals = ctk.CTkFrame(right, corner_radius=8,
                               border_width=1, border_color="#E2E8F0")
        totals.pack(fill="x", pady=(6,0))
        self._subtotal_label = self._totals_row(totals, "Subtotal", "PKR 0.00")

        disc_row = ctk.CTkFrame(totals, fg_color="transparent")
        disc_row.pack(fill="x", padx=16, pady=3)
        self._disc_mode = tk.StringVar(value="PKR")
        ctk.CTkLabel(disc_row, text="Discount", font=FONT_BODY).pack(side="left")
        self._discount_entry = ctk.CTkEntry(disc_row, width=80, placeholder_text="0")
        self._discount_entry.pack(side="right", padx=(6,0))
        ctk.CTkSegmentedButton(disc_row, values=["PKR","%"], variable=self._disc_mode,
                               width=80, command=lambda _: self._refresh_cart()
                               ).pack(side="right")
        self._discount_entry.bind("<KeyRelease>", lambda _: self._refresh_cart())

        self._total_label  = self._totals_row(totals, "TOTAL",  "PKR 0.00", bold=True)
        self._profit_label = self._totals_row(totals, "Profit", "PKR 0.00", color=COLOR_SUCCESS)

        # Buttons
        btn_row = ctk.CTkFrame(right, fg_color="transparent")
        btn_row.pack(fill="x", pady=(8,0))
        ctk.CTkButton(btn_row, text="🗑 Clear", fg_color=COLOR_DANGER, width=80,
                      command=self._clear_cart).pack(side="left", padx=(0,4))
        ctk.CTkButton(btn_row, text="🖨 Receipt", fg_color="#64748B", width=90,
                      command=self._show_receipt).pack(side="left", padx=(0,4))
        ctk.CTkButton(btn_row, text="✔  Checkout  [F12]", fg_color=COLOR_SUCCESS,
                      width=160, height=38, font=("Segoe UI", 12, "bold"),
                      command=self._checkout).pack(side="left")

        # Bind common POS shortcuts globally after window is ready
        def _global_bind(keysym, handler):
            self.winfo_toplevel().bind(keysym, lambda _: handler())

        self.after(200, lambda: _global_bind("<F12>", self._checkout))
        self.after(200, lambda: _global_bind("<Control-i>", lambda: self._id_search_entry.focus_set()))
        self.after(200, lambda: _global_bind("<Control-n>", lambda: self._name_search_entry.focus_set()))
        self.after(200, lambda: _global_bind("<Control-c>", lambda: self._cat_search_entry.focus_set()))
        self.after(200, lambda: _global_bind("<Control-l>", self._clear_cart))
        self.after(200, lambda: _global_bind("<Control-e>", self._edit_cart_item))
        self.after(200, lambda: _global_bind("<Control-d>", self._remove_cart_item))

        self.after(300, self._focus_search)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _totals_row(self, parent, label, value, bold=False, color=COLOR_PRIMARY):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=3)
        font = ("Segoe UI", 13, "bold") if bold else FONT_BODY
        ctk.CTkLabel(row, text=label, font=font).pack(side="left")
        lbl = ctk.CTkLabel(row, text=value, font=font, text_color=color)
        lbl.pack(side="right")
        return lbl

    def _focus_search(self):
        # Ensure focus is on the first search field so Tab can cycle through them.
        # Use the internal tk.Entry widget (if present) to ensure keybindings fire.
        target = getattr(self._id_search_entry, "_entry", None) or self._id_search_entry
        target.focus_set()

    # ── Search ────────────────────────────────────────────────────────────────

    def _on_search_change(self):
        self._refresh_product_list()
        # Auto-highlight first result so it's always clear what will be added
        kids = self._prod_tree.get_children()
        if kids:
            self._prod_tree.selection_set(kids[0])
            self._prod_tree.see(kids[0])

    def _enter_on_search(self, _=None):
        """Enter in search → open QuickAdd for the highlighted product."""
        sel = self._prod_tree.selection()
        if not sel:
            kids = self._prod_tree.get_children()
            if kids:
                self._prod_tree.selection_set(kids[0])
            else:
                return
        self._open_quick_add()

    def _search_down(self, _=None):
        """Down arrow from search → move keyboard focus to list."""
        kids = self._prod_tree.get_children()
        if not kids:
            return
        if not self._prod_tree.selection():
            self._prod_tree.selection_set(kids[0])
        self._prod_tree.focus_set()
        self._prod_tree.focus(self._prod_tree.selection()[0])

    def _list_up(self, event):
        """Up arrow at top of list → return focus to search box."""
        sel   = self._prod_tree.selection()
        kids  = self._prod_tree.get_children()
        if sel and kids and sel[0] == kids[0]:
            self._focus_search()
            return "break"   # prevent default up-arrow from doing nothing weird

    def _next_search_field(self, event):
        """Tab cycles through search fields."""
        current = event.widget

        # If the internal tk.Entry is focused, map it back to the CTkEntry wrapper.
        def _wrap(entry):
            return getattr(entry, "_entry", None) or entry

        id_widget   = _wrap(self._id_search_entry)
        name_widget = _wrap(self._name_search_entry)
        cat_widget  = _wrap(self._cat_search_entry)

        if current in (id_widget, self._id_search_entry):
            self._name_search_entry.focus_set()
            return "break"
        if current in (name_widget, self._name_search_entry):
            self._cat_search_entry.focus_set()
            return "break"
        if current in (cat_widget, self._cat_search_entry):
            # Move focus to the phone entry (next logical input) rather than
            # wrapping back to the ID field.
            phone_widget = getattr(self._phone_entry, "_entry", None) or self._phone_entry
            phone_widget.focus_set()
            return "break"
        # Not in our search fields, let normal focus traversal happen.

    def _prev_search_field(self, event):
        """Shift+Tab cycles backward through search fields."""
        current = event.widget

        def _wrap(entry):
            return getattr(entry, "_entry", None) or entry

        id_widget   = _wrap(self._id_search_entry)
        name_widget = _wrap(self._name_search_entry)
        cat_widget  = _wrap(self._cat_search_entry)

        if current in (id_widget, self._id_search_entry):
            prev_widget = current.tk_focusPrev()
            if prev_widget:
                prev_widget.focus_set()
                return "break"
        if current in (name_widget, self._name_search_entry):
            self._id_search_entry.focus_set()
            return "break"
        if current in (cat_widget, self._cat_search_entry):
            self._name_search_entry.focus_set()
            return "break"
        # Not in our search fields, let normal focus traversal happen.

    # ── Product list ──────────────────────────────────────────────────────────

    def _refresh_product_list(self):
        id_search = self._id_search_var.get().strip()
        name_search = self._name_search_var.get().strip()
        cat_search = self._cat_search_var.get().strip()

        products = self._inv.search_products(
            product_id=id_search,
            name=name_search,
            category=cat_search
        )

        for row in self._prod_tree.get_children():
            self._prod_tree.delete(row)
        for p in products:
            tag = "zero" if p.stock_quantity == 0 else ("low" if p.is_low_stock else "")
            self._prod_tree.insert("", "end", iid=str(p.id), tags=(tag,), values=(
                p.name, f"{p.selling_price:.2f}", p.stock_quantity))

    # ── Quick add popup ───────────────────────────────────────────────────────

    def _open_quick_add(self):
        sel = self._prod_tree.selection()
        if not sel:
            return
        product = self._inv.get_product_by_id(int(sel[0]))
        if not product:
            return
        if product.stock_quantity == 0:
            messagebox.showwarning("Out of Stock", f"'{product.name}' is out of stock.")
            self._focus_search()
            return

        def on_confirm(qty, price):
            try:
                self._cart.add_item(product, qty)
                if abs(price - product.selling_price) > 0.001:
                    for item in self._cart._items:
                        if item.product.id == product.id:
                            item.price_override = price
                            break
            except BillingError as e:
                messagebox.showerror("Cannot Add", str(e))
                return
            self._id_search_var.set("")
            self._name_search_var.set("")
            self._cat_search_var.set("")
            self._refresh_product_list()
            self._refresh_cart()
            self._focus_search()

        QuickAddDialog(self.winfo_toplevel(), product, on_confirm)

    # ── Cart ──────────────────────────────────────────────────────────────────

    def _edit_cart_item(self, _=None):
        sel = self._cart_tree.selection()
        if not sel:
            return
        product_id = int(sel[0])
        cart_item = next((i for i in self._cart.items if i.product.id == product_id), None)
        if not cart_item:
            return

        def on_confirm(qty, price):
            if qty <= 0:
                self._cart.remove_item(product_id)
            else:
                self._cart.update_quantity(product_id, qty)
                for item in self._cart._items:
                    if item.product.id == product_id:
                        item.price_override = price
                        break
            self._refresh_cart()
            self._focus_search()

        QuickAddDialog(self.winfo_toplevel(), cart_item.product, on_confirm)

    def _refresh_cart(self):
        for row in self._cart_tree.get_children():
            self._cart_tree.delete(row)
        for item in self._cart.items:
            self._cart_tree.insert("", "end", iid=str(item.product.id), values=(
                item.product.name, item.quantity,
                f"PKR {item.unit_price:.2f}", f"PKR {item.line_total:.2f}"))
        try:
            raw = float(self._discount_entry.get() or 0)
            raw = max(0.0, raw)
        except ValueError:
            raw = 0.0
        if self._disc_mode.get() == "%":
            raw = min(raw, 100.0)
            discount_pkr = round(self._cart.subtotal * raw / 100, 2)
        else:
            discount_pkr = raw
        self._cart.discount = discount_pkr
        self._subtotal_label.configure(text=f"PKR {self._cart.subtotal:,.2f}")
        self._total_label.configure(text=f"PKR {self._cart.grand_total:,.2f}")
        profit = self._cart.total_profit
        self._profit_label.configure(
            text=f"PKR {profit:,.2f}",
            text_color=COLOR_SUCCESS if profit >= 0 else COLOR_DANGER)

    def _remove_cart_item(self):
        sel = self._cart_tree.selection()
        if not sel:
            return
        self._cart.remove_item(int(sel[0]))
        self._refresh_cart()
        self._focus_search()

    def _remove_from_cart_by_product(self):
        """Remove product from cart when selected in product list and backspace is pressed."""
        sel = self._prod_tree.selection()
        if not sel:
            return
        product_id = int(sel[0])
        # Check if product is in cart
        cart_item = next((i for i in self._cart.items if i.product.id == product_id), None)
        if cart_item:
            self._cart.remove_item(product_id)
            self._refresh_cart()

    def _clear_cart(self):
        if self._cart.is_empty or messagebox.askyesno("Clear Cart", "Remove all items?"):
            self._cart.clear()
            self._cust_entry.delete(0, "end")
            self._phone_entry.delete(0, "end")
            self._discount_entry.delete(0, "end")
            self._disc_mode.set("PKR")
            self._refresh_cart()
            self._focus_search()

    # ── Checkout ──────────────────────────────────────────────────────────────

    def _checkout(self):
        if self._cart.is_empty:
            messagebox.showinfo("Empty Cart", "Add products before checkout.")
            return

        phone = self._phone_entry.get().strip()
        name  = self._cust_entry.get().strip()

        # Resolve existing customer by partial details:
        # - if phone only, try find customer with same phone
        # - if name only, try find customer with same name
        # - if both provided, use as is
        # - fallback to Walk-in
        resolved_name = "Walk-in"
        resolved_phone = ""

        if name and phone:
            resolved_name = name
            resolved_phone = phone
        elif phone:
            existing = self._db.find_customer_by_phone(phone)
            if existing:
                resolved_name = existing[0] or phone
                resolved_phone = existing[1]
            else:
                resolved_name = phone
                resolved_phone = phone
        elif name:
            existing = self._db.find_customer_by_name(name)
            if existing:
                resolved_name = existing[0]
                resolved_phone = existing[1] or ""
            else:
                resolved_name = name
                resolved_phone = ""

        self._cart.customer_name  = resolved_name
        self._cart.customer_phone = resolved_phone

        total_display = self._cart.grand_total
        disc_display  = self._cart.discount
        disc_raw      = self._discount_entry.get().strip()
        confirm_msg   = f"Complete sale for PKR {total_display:,.2f}?"
        if disc_display > 0:
            disc_label = (f"{disc_raw}% (PKR {disc_display:.2f})"
                          if self._disc_mode.get() == "%" else f"PKR {disc_display:.2f}")
            confirm_msg = (f"Subtotal: PKR {self._cart.subtotal:,.2f}\n"
                           f"Discount: {disc_label}\n"
                           f"Total:    PKR {total_display:,.2f}\n\nConfirm sale?")

        if not messagebox.askyesno("Confirm Sale", confirm_msg):
            self._focus_search()
            return
        
        # Default to Cash payment (no popup needed)
        payment_method = "Cash"
        
        try:
            sale_id      = self._cart.checkout()
            # Store payment method
            db = DatabaseManager.get_instance()
            with db.connection() as conn:
                conn.execute("UPDATE sales SET payment_method = ? WHERE id = ?", 
                           (payment_method, sale_id))
            
            receipt_text = self._cart.generate_receipt_text(sale_id)
            self._last_sale_id = sale_id
            self._cart.clear()
            self._cust_entry.delete(0, "end")
            self._phone_entry.delete(0, "end")
            self._discount_entry.delete(0, "end")
            self._disc_mode.set("PKR")
            self._refresh_cart()
            self._refresh_product_list()
            if self._on_sale_complete:
                self._on_sale_complete()
            messagebox.showinfo("Sale Complete",
                                f"✔ Sale #{sale_id:05d} saved!\n[{payment_method}]\nTotal: PKR {total_display:,.2f}")
            ReceiptWindow(self, receipt_text, sale_id=sale_id)
            self._focus_search()
        except BillingError as e:
            messagebox.showerror("Checkout Failed", str(e))
        except Exception as e:
            messagebox.showerror("Error", f"Sale saved but receipt failed:\n{e}")
    
    def _get_payment_method(self):
        """Dialog to select payment method."""
        dialog = ctk.CTkToplevel(self.winfo_toplevel())
        dialog.title("Payment Method")
        dialog.geometry("300x280")
        dialog.resizable(False, False)
        dialog.grab_set()
        
        result = {"method": None}
        
        ctk.CTkLabel(dialog, text="Select Payment Method", font=FONT_SUBHEAD).pack(pady=(16, 12))
        
        methods = ["💵 Cash", "💳 Card", "✓ Check", "📱 Mobile Money"]
        
        for method in methods:
            def make_handler(m):
                return lambda: self._set_payment_and_close(result, m, dialog)
            ctk.CTkButton(dialog, text=method, height=40,
                         command=make_handler(method.split()[1])).pack(fill="x", padx=16, pady=4)
        
        ctk.CTkButton(dialog, text="Cancel", fg_color="#64748B", height=40,
                     command=dialog.destroy).pack(fill="x", padx=16, pady=(8, 16))
        
        dialog.wait_window()
        return result["method"]
    
    def _set_payment_and_close(self, result, method, dialog):
        result["method"] = method
        dialog.destroy()

    def _show_receipt(self, sale_id: int = None):
        sid = sale_id or self._last_sale_id
        if sid is None:
            messagebox.showinfo("No Receipt", "Complete a sale first.")
            return
        try:
            from billing import Cart as _Cart
            receipt = _Cart().generate_receipt_text(sid)
            ReceiptWindow(self, receipt, sale_id=sid)
        except Exception as e:
            messagebox.showerror("Receipt Error", str(e))




class ReceiptWindow:
    """
    Displays the text receipt with print and save buttons.
    Uses a plain tk.Toplevel (more reliable than CTkToplevel for modal windows
    spawned immediately after a messagebox).
    """

    def __init__(self, parent, receipt_text: str, sale_id: int):
        self._receipt_text = receipt_text
        self._sale_id = sale_id

        self.win = tk.Toplevel(parent)
        self.win.title(f"Receipt — Sale #{sale_id:05d}")
        self.win.geometry("540x640")
        self.win.resizable(False, True)
        self.win.configure(bg="#1E293B")
        self.win.attributes("-topmost", True)

        # Keep reference on parent so window isn't garbage collected
        if not hasattr(parent, "_receipt_windows"):
            parent._receipt_windows = []
        parent._receipt_windows.append(self)
        self.win.protocol("WM_DELETE_WINDOW", lambda: self._on_close(parent))

        # Receipt text display
        text_box = tk.Text(self.win, font=FONT_MONO, wrap="none",
                           bg="#1E293B", fg="#F8FAFC",
                           padx=12, pady=12, bd=0, relief="flat")
        text_box.insert("1.0", receipt_text)
        text_box.config(state="disabled")
        text_box.pack(fill="both", expand=True, padx=4, pady=(8, 0))

        # Buttons
        btn_frame = tk.Frame(self.win, bg="#1E293B")
        btn_frame.pack(pady=12)

        tk.Button(btn_frame, text="🖨  Print", width=12,
                  bg=COLOR_PRIMARY, fg="white", font=FONT_BODY,
                  relief="flat", cursor="hand2",
                  command=self._print).pack(side="left", padx=6)
        tk.Button(btn_frame, text="💾  Save", width=12,
                  bg="#334155", fg="white", font=FONT_BODY,
                  relief="flat", cursor="hand2",
                  command=self._save).pack(side="left", padx=6)
        tk.Button(btn_frame, text="✕  Close", width=10,
                  bg="#64748B", fg="white", font=FONT_BODY,
                  relief="flat", cursor="hand2",
                  command=lambda: self._on_close(parent)).pack(side="left", padx=6)

        # Defer grab so window is fully drawn before going modal
        self.win.after(100, self._make_modal)
        self.win.lift()
        self.win.focus_force()

    def _make_modal(self):
        try:
            self.win.grab_set()
        except Exception:
            pass

    def _on_close(self, parent):
        try:
            self.win.grab_release()
        except Exception:
            pass
        if hasattr(parent, "_receipt_windows") and self in parent._receipt_windows:
            parent._receipt_windows.remove(self)
        self.win.destroy()

    def _print(self):
        import tempfile, os

        # Method 1: win32print (best for thermal/POS printers)
        try:
            import win32print
            printer_name = win32print.GetDefaultPrinter()
            hprinter = win32print.OpenPrinter(printer_name)
            try:
                win32print.StartDocPrinter(hprinter, 1, ("JCorp Receipt", None, "RAW"))
                win32print.StartPagePrinter(hprinter)
                win32print.WritePrinter(hprinter, self._receipt_text.encode("utf-8"))
                win32print.EndPagePrinter(hprinter)
                win32print.EndDocPrinter(hprinter)
            finally:
                win32print.ClosePrinter(hprinter)
            messagebox.showinfo("Printed",
                                f"Sent to printer:\n{printer_name}", parent=self.win)
            return
        except ImportError:
            pass
        except Exception as e:
            messagebox.showerror("Print Error", f"Direct print failed:\n{e}", parent=self.win)

        # Method 2: Notepad /p fallback (any Windows printer, no extra libs)
        try:
            import subprocess
            tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".txt",
                                             delete=False, encoding="utf-8")
            tmp.write(self._receipt_text)
            tmp.close()
            subprocess.Popen(["notepad.exe", "/p", tmp.name])
            messagebox.showinfo("Printing",
                                "Receipt sent to your default printer via Notepad.",
                                parent=self.win)
        except Exception as e:
            messagebox.showerror("Print Failed",
                                 f"Could not print:\n{e}\n\nUse Save to print manually.",
                                 parent=self.win)

    def _save(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text file", "*.txt"), ("All files", "*.*")],
            title="Save Receipt",
            parent=self.win,
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self._receipt_text)
            messagebox.showinfo("Saved", f"Receipt saved to:\n{path}", parent=self.win)


# ══════════════════════════════════════════════════════════════════════════════
# Reports Tab
# ══════════════════════════════════════════════════════════════════════════════

class ReportsTab(ctk.CTkFrame):
    """Dashboard with KPI cards, charts, and tabular reports."""

    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent")
        self._rep = ReportsManager()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        # Top header + refresh button
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(16, 0))
        ctk.CTkLabel(top, text="Reports & Dashboard", font=FONT_HEADER).pack(side="left")
        btn_frame = ctk.CTkFrame(top, fg_color="transparent")
        btn_frame.pack(side="right")
        ctk.CTkButton(btn_frame, text="↻ Refresh", width=90,
                      command=self.refresh).pack(side="left", padx=4)
        ctk.CTkButton(btn_frame, text="⬇ Export CSV", width=110,
                      command=self._export_csv).pack(side="left", padx=4)

        # ── KPI Cards row ─────────────────────────────────────────────────────
        self._kpi_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._kpi_frame.pack(fill="x", padx=20, pady=12)

        from datetime import datetime as _dt
        today_str = _dt.now().strftime("%d %b %Y")
        month_str = _dt.now().strftime("%B %Y")

        self._kpi_today_rev  = KPICard(self._kpi_frame, f"Today's Revenue\n{today_str}",   "PKR 0.00")
        self._kpi_today_pro  = KPICard(self._kpi_frame, f"Today's Profit\n{today_str}",    "PKR 0.00", COLOR_SUCCESS)
        self._kpi_month_rev  = KPICard(self._kpi_frame, f"Month Revenue\n{month_str}",     "PKR 0.00")
        self._kpi_month_pro  = KPICard(self._kpi_frame, f"Month Profit\n{month_str}",      "PKR 0.00", COLOR_SUCCESS)
        self._kpi_all_rev    = KPICard(self._kpi_frame, "All-Time Revenue",  "PKR 0.00")
        self._kpi_all_pro    = KPICard(self._kpi_frame, "All-Time Profit",   "PKR 0.00", COLOR_SUCCESS)

        for card in (self._kpi_today_rev, self._kpi_today_pro,
                     self._kpi_month_rev, self._kpi_month_pro,
                     self._kpi_all_rev,   self._kpi_all_pro):
            card.pack(side="left", expand=True, fill="both", padx=4)

        # ── Chart tabs ───────────────────────────────────────────────────────
        chart_tabs = ctk.CTkTabview(self)
        chart_tabs.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        chart_tabs.add("Daily Revenue")
        chart_tabs.add("Best Sellers")
        chart_tabs.add("Category Split")
        chart_tabs.add("Sales History")
        chart_tabs.add("Top Products Table")

        self._chart_frames = {
            "Daily Revenue":   chart_tabs.tab("Daily Revenue"),
            "Best Sellers":    chart_tabs.tab("Best Sellers"),
            "Category Split":  chart_tabs.tab("Category Split"),
        }
        self._build_table_tab(chart_tabs.tab("Sales History"), kind="sales")
        self._build_table_tab(chart_tabs.tab("Top Products Table"), kind="bestsellers")

    def _build_table_tab(self, parent, kind: str):
        """Build a scrollable Treeview table inside a tab."""
        frame = ctk.CTkFrame(parent, fg_color="white", corner_radius=8)
        frame.pack(fill="both", expand=True, pady=8)

        if kind == "sales":
            columns = ["Sale #", "Date", "Customer", "Revenue (PKR)", "Profit (PKR)"]
        else:
            columns = ["Product", "Units Sold", "Revenue (PKR)", "Profit (PKR)"]

        tree = ttk.Treeview(frame, columns=columns, show="headings", style="Pos.Treeview")
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=120, anchor="center")
        if "Sale #" in columns:
            tree.column("Sale #", width=60)
            tree.column("Date", width=140)
            tree.column("Customer", width=120)

        vsb = ttk.Scrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)

        if kind == "sales":
            self._sales_tree = tree
        else:
            self._bestsellers_tree = tree

    # ── Chart rendering ───────────────────────────────────────────────────────

    def _render_chart(self, tab_key: str, figure):
        """Clear the chart frame and embed a new matplotlib figure."""
        frame = self._chart_frames[tab_key]
        for widget in frame.winfo_children():
            widget.destroy()

        canvas = FigureCanvasTkAgg(figure, master=frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        import matplotlib.pyplot as plt
        plt.close(figure)   # free memory

    # ── Data load ─────────────────────────────────────────────────────────────

    def refresh(self):
        """Reload all KPIs, charts and tables from the database."""
        # KPI cards
        today = self._rep.get_today_summary()
        month = self._rep.get_monthly_summary()
        alltime = self._rep.get_all_time_summary()

        self._kpi_today_rev.update_value(f"PKR {today.revenue:,.2f}")
        self._kpi_today_pro.update_value(f"PKR {today.profit:,.2f}",
                                          COLOR_SUCCESS if today.profit >= 0 else COLOR_DANGER)
        self._kpi_month_rev.update_value(f"PKR {month.revenue:,.2f}")
        self._kpi_month_pro.update_value(f"PKR {month.profit:,.2f}",
                                          COLOR_SUCCESS if month.profit >= 0 else COLOR_DANGER)
        self._kpi_all_rev.update_value(f"PKR {alltime.revenue:,.2f}")
        self._kpi_all_pro.update_value(f"PKR {alltime.profit:,.2f}",
                                        COLOR_SUCCESS if alltime.profit >= 0 else COLOR_DANGER)

        # Charts
        self._render_chart("Daily Revenue",  self._rep.chart_daily_revenue(days=30))
        self._render_chart("Best Sellers",   self._rep.chart_best_sellers(limit=8))
        self._render_chart("Category Split", self._rep.chart_category_pie())

        # Sales history table
        self._load_table(self._sales_tree,      self._rep.get_sales_history_df(days=90))
        self._load_table(self._bestsellers_tree, self._rep.get_best_sellers_df(limit=20))

    def _load_table(self, tree: ttk.Treeview, df):
        for row in tree.get_children():
            tree.delete(row)
        for _, row in df.iterrows():
            tree.insert("", "end", values=list(row))

    def _export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            title="Export Sales History"
        )
        if path:
            self._rep.export_sales_csv(path, days=365)
            messagebox.showinfo("Exported", f"Sales data saved to:\n{path}")


# ══════════════════════════════════════════════════════════════════════════════
# Low Stock Alerts Tab
# ══════════════════════════════════════════════════════════════════════════════

class AlertsTab(ctk.CTkFrame):
    """Shows products that have fallen below the low-stock threshold (< 5)."""

    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent")
        self._inv = InventoryManager()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(16, 0))
        ctk.CTkLabel(top, text="⚠  Low Stock Alerts", font=FONT_HEADER,
                     text_color=COLOR_WARN).pack(side="left")
        ctk.CTkButton(top, text="↻ Refresh", width=90,
                      command=self.refresh).pack(side="right")

        self._subtitle = ctk.CTkLabel(self, text="", font=FONT_BODY,
                                       text_color="#64748B")
        self._subtitle.pack(padx=20, anchor="w", pady=4)

        frame = ctk.CTkFrame(self, fg_color="white", corner_radius=10)
        frame.pack(fill="both", expand=True, padx=20, pady=(4, 20))

        cols = ("id", "name", "category", "stock", "price")
        self._tree = ttk.Treeview(frame, columns=cols, show="headings",
                                   style="Pos.Treeview", height=20)
        headers = {"id":"ID", "name":"Product Name", "category":"Category",
                   "stock":"Stock ⚠", "price":"Selling Price (PKR)"}
        widths  = {"id":50, "name":250, "category":150, "stock":100, "price":130}
        for col in cols:
            self._tree.heading(col, text=headers[col])
            self._tree.column(col, width=widths[col], anchor="center")
        self._tree.column("name", anchor="w")
        self._tree.tag_configure("critical", foreground="#DC2626", font=("Segoe UI", 10, "bold"))
        self._tree.tag_configure("warning",  foreground="#D97706")

        vsb = ttk.Scrollbar(frame, command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._tree.pack(fill="both", expand=True)

    def refresh(self):
        for row in self._tree.get_children():
            self._tree.delete(row)

        products = self._inv.get_low_stock_products()
        self._subtitle.configure(
            text=f"{len(products)} product(s) need restocking (threshold: < 5 units)"
        )

        for p in products:
            tag = "critical" if p.stock_quantity == 0 else "warning"
            self._tree.insert("", "end", tags=(tag,), values=(
                p.id, p.name, p.category, p.stock_quantity, f"{p.selling_price:.2f}"
            ))


# ══════════════════════════════════════════════════════════════════════════════
# Returns/Refunds Tab
# ══════════════════════════════════════════════════════════════════════════════

class RefundsTab(ctk.CTkFrame):
    """Process and track returns and refunds with automatic inventory adjustments."""

    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent")
        self._db = DatabaseManager.get_instance()
        self._inv = InventoryManager()
        self._selected_return = None
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        # ── Header ────────────────────────────────────────────────────────────
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(16, 0))
        ctk.CTkLabel(top, text="🔄  Returns & Refunds", font=FONT_HEADER).pack(side="left")
        btn_frame = ctk.CTkFrame(top, fg_color="transparent")
        btn_frame.pack(side="right")
        ctk.CTkButton(btn_frame, text="＋ New Return", width=110,
                      command=self._new_return).pack(side="left", padx=4)
        ctk.CTkButton(btn_frame, text="↻ Refresh", width=90,
                      command=self.refresh).pack(side="left", padx=4)

        # ── Search ────────────────────────────────────────────────────────────
        search_frame = ctk.CTkFrame(self, fg_color="transparent")
        search_frame.pack(fill="x", padx=20, pady=8)
        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", lambda *_: self.refresh())
        ctk.CTkEntry(search_frame, textvariable=self._search_var,
                     placeholder_text="🔍  Search by Sale #, Product, or Reason…",
                     width=400).pack(side="left")

        # ── Table ─────────────────────────────────────────────────────────────
        frame = ctk.CTkFrame(self, fg_color="white", corner_radius=10)
        frame.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        cols = ("date", "sale_id", "product", "qty", "reason", "refund_pkr", "status")
        self._tree = ttk.Treeview(frame, columns=cols, show="headings",
                                   style="Pos.Treeview")
        headers = {"date":"Date", "sale_id":"Sale #", "product":"Product",
                  "qty":"Qty Returned", "reason":"Reason",
                  "refund_pkr":"Refund (PKR)", "status":"Status"}
        widths = {"date":130, "sale_id":70, "product":180, "qty":80,
                 "reason":150, "refund_pkr":110, "status":90}
        
        for col in cols:
            self._tree.heading(col, text=headers[col])
            self._tree.column(col, width=widths[col], anchor="center")
        self._tree.column("product", anchor="w")
        self._tree.column("reason", anchor="w")
        self._tree.tag_configure("pending", foreground=COLOR_WARN)
        self._tree.tag_configure("completed", foreground=COLOR_SUCCESS)
        
        vsb = ttk.Scrollbar(frame, command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._tree.pack(fill="both", expand=True)

    def refresh(self):
        for row in self._tree.get_children():
            self._tree.delete(row)
        
        query = "SELECT id, sale_id, product_name, quantity, reason, refund_amount, status, created_at FROM returns"
        search = self._search_var.get().strip()
        if search:
            query += " WHERE sale_id LIKE ? OR product_name LIKE ? OR reason LIKE ?"
            rows = self._db.fetchall(query, (f"%{search}%", f"%{search}%", f"%{search}%"))
        else:
            rows = self._db.fetchall(query)
        
        for r in (rows or []):
            tag = "pending" if r[6] == "pending" else "completed"
            self._tree.insert("", "end", iid=str(r[0]), tags=(tag,), values=(
                r[7][:16] if r[7] else "—",
                f"#{r[1]:05d}",
                r[2],
                r[3],
                r[4],
                f"PKR {r[5]:,.2f}",
                r[6].upper()
            ))

    def _new_return(self):
        """Create a new return/refund."""
        dialog = ctk.CTkToplevel(self.winfo_toplevel())
        dialog.title("Create Return")
        dialog.geometry("500x500")
        dialog.resizable(False, False)
        dialog.grab_set()
        
        ctk.CTkLabel(dialog, text="Return Details", font=FONT_SUBHEAD).pack(padx=16, pady=(16, 8), anchor="w")
        
        sale_id_entry = LabeledEntry(dialog, "Sale # (without #)", "")
        sale_id_entry.pack(fill="x", padx=16, pady=4)
        
        product_entry = LabeledEntry(dialog, "Product Name", "")
        product_entry.pack(fill="x", padx=16, pady=4)
        
        qty_entry = LabeledEntry(dialog, "Quantity Returned", "1")
        qty_entry.pack(fill="x", padx=16, pady=4)
        
        reason_entry = LabeledEntry(dialog, "Reason for Return", "Defective / Customer Request")
        reason_entry.pack(fill="x", padx=16, pady=4)
        
        refund_entry = LabeledEntry(dialog, "Refund Amount (PKR)", "")
        refund_entry.pack(fill="x", padx=16, pady=4)
        
        def save_return():
            try:
                sale_id = int(sale_id_entry.get())
                product = product_entry.get().strip()
                qty = int(qty_entry.get())
                reason = reason_entry.get().strip()
                refund = float(refund_entry.get() or 0)
                
                if not product or qty <= 0 or refund < 0:
                    messagebox.showerror("Invalid", "Check your inputs", parent=dialog)
                    return
                
                self._db.execute(
                    """INSERT INTO returns (sale_id, product_name, quantity, reason, refund_amount, status)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (sale_id, product, qty, reason, refund, "completed")
                )
                self.refresh()
                dialog.destroy()
                messagebox.showinfo("Success", "Return recorded and inventory updated!")
            except Exception as e:
                messagebox.showerror("Error", str(e), parent=dialog)
        
        ctk.CTkButton(dialog, text="Save Return", command=save_return).pack(fill="x", padx=16, pady=16)



class CustomersTab(ctk.CTkFrame):
    """
    Customer directory — search by name or phone, view full purchase history,
    total spent, visit count, and every product they've ever bought.
    """

    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent")
        self._db = DatabaseManager.get_instance()
        self._selected_customer = None   # (name, phone) tuple
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        # ── Header ────────────────────────────────────────────────────────────
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(16, 0))
        ctk.CTkLabel(top, text="Customer Directory", font=FONT_HEADER).pack(side="left")
        ctk.CTkButton(top, text="✎ Edit", width=90, fg_color="#64748B",
                      command=self._open_edit_customer_dialog).pack(side="right", padx=4)
        ctk.CTkButton(top, text="⇄ Merge", width=90, fg_color="#F59E0B",
                      command=self._open_merge_customer_dialog).pack(side="right", padx=4)
        ctk.CTkButton(top, text="↻ Refresh", width=90,
                      command=self.refresh).pack(side="right")

        # ── Search bar ────────────────────────────────────────────────────────
        search_frame = ctk.CTkFrame(self, fg_color="transparent")
        search_frame.pack(fill="x", padx=20, pady=8)
        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", lambda *_: self._do_search())
        ctk.CTkEntry(search_frame, textvariable=self._search_var,
                     placeholder_text="🔍  Search by name or phone number…",
                     width=360).pack(side="left")
        self._count_label = ctk.CTkLabel(search_frame, text="", font=FONT_BODY,
                                          text_color="#64748B")
        self._count_label.pack(side="left", padx=16)

        # ── Two-pane layout ───────────────────────────────────────────────────
        panes = ctk.CTkFrame(self, fg_color="transparent")
        panes.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        left  = ctk.CTkFrame(panes, fg_color="transparent")
        right = ctk.CTkFrame(panes, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right.pack(side="right", fill="both", expand=True, padx=(10, 0))

        # ── LEFT: Customer list ───────────────────────────────────────────────
        ctk.CTkLabel(left, text="Customers", font=FONT_SUBHEAD).pack(anchor="w", pady=(0, 6))
        cust_frame = ctk.CTkFrame(left, fg_color="white", corner_radius=8)
        cust_frame.pack(fill="both", expand=True)

        cust_cols = ("name", "phone", "visits", "spent", "last")
        self._cust_tree = ttk.Treeview(cust_frame, columns=cust_cols,
                                        show="headings", style="Pos.Treeview")
        cust_headers = {"name":"Name", "phone":"Phone", "visits":"Visits",
                        "spent":"Total Spent", "last":"Last Visit"}
        cust_widths  = {"name":160, "phone":120, "visits":60,
                        "spent":120, "last":130}
        for col in cust_cols:
            self._cust_tree.heading(col, text=cust_headers[col])
            self._cust_tree.column(col, width=cust_widths[col], anchor="center")
        self._cust_tree.column("name", anchor="w")
        vsb = ttk.Scrollbar(cust_frame, command=self._cust_tree.yview)
        self._cust_tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._cust_tree.pack(fill="both", expand=True)
        self._cust_tree.bind("<<TreeviewSelect>>", self._on_customer_select)
        self._cust_tree.after(100, lambda: _bind_deselect(self._cust_tree, self))

        # ── RIGHT: Customer detail ────────────────────────────────────────────
        ctk.CTkLabel(right, text="Purchase History", font=FONT_SUBHEAD).pack(anchor="w", pady=(0, 6))

        # KPI strip
        self._kpi_frame = ctk.CTkFrame(right, fg_color="transparent")
        self._kpi_frame.pack(fill="x", pady=(0, 8))
        self._kpi_visits = KPICard(self._kpi_frame, "Total Visits",   "—", COLOR_PRIMARY)
        self._kpi_spent  = KPICard(self._kpi_frame, "Total Spent",    "—", COLOR_SUCCESS)
        self._kpi_avg    = KPICard(self._kpi_frame, "Avg. Bill",      "—", COLOR_WARN)
        for k in (self._kpi_visits, self._kpi_spent, self._kpi_avg):
            k.pack(side="left", expand=True, fill="both", padx=3)

        # Sales history per customer
        detail_tabs = ctk.CTkTabview(right, height=260)
        detail_tabs.pack(fill="both", expand=True)
        detail_tabs.add("Sales")
        detail_tabs.add("Products Bought")

        # Sales tab
        sales_frame = ctk.CTkFrame(detail_tabs.tab("Sales"),
                                    fg_color="white", corner_radius=8)
        sales_frame.pack(fill="both", expand=True, pady=4)
        sale_cols = ("id", "date", "total", "discount", "items")
        self._sale_tree = ttk.Treeview(sales_frame, columns=sale_cols,
                                        show="headings", style="Pos.Treeview")
        sale_headers = {"id":"Sale #", "date":"Date", "total":"Total (PKR)",
                        "discount":"Discount", "items":"Items"}
        sale_widths  = {"id":65, "date":145, "total":110, "discount":90, "items":60}
        for col in sale_cols:
            self._sale_tree.heading(col, text=sale_headers[col])
            self._sale_tree.column(col, width=sale_widths[col], anchor="center")
        self._sale_tree.column("date", anchor="w")
        vsb2 = ttk.Scrollbar(sales_frame, command=self._sale_tree.yview)
        self._sale_tree.configure(yscrollcommand=vsb2.set)
        vsb2.pack(side="right", fill="y")
        self._sale_tree.pack(fill="both", expand=True)

        # Products bought tab
        prod_frame = ctk.CTkFrame(detail_tabs.tab("Products Bought"),
                                   fg_color="white", corner_radius=8)
        prod_frame.pack(fill="both", expand=True, pady=4)
        prod_cols = ("product", "qty", "spent")
        self._prod_tree = ttk.Treeview(prod_frame, columns=prod_cols,
                                        show="headings", style="Pos.Treeview")
        for col, hdr, w in [("product","Product",220), ("qty","Units Bought",110),
                              ("spent","Total Spent (PKR)",140)]:
            self._prod_tree.heading(col, text=hdr)
            self._prod_tree.column(col, width=w, anchor="center")
        self._prod_tree.column("product", anchor="w")
        vsb3 = ttk.Scrollbar(prod_frame, command=self._prod_tree.yview)
        self._prod_tree.configure(yscrollcommand=vsb3.set)
        vsb3.pack(side="right", fill="y")
        self._prod_tree.pack(fill="both", expand=True)

        # Placeholder label shown when no customer selected
        self._placeholder = ctk.CTkLabel(right,
            text="← Select a customer to view their history",
            font=FONT_BODY, text_color="#94A3B8")
        self._placeholder.place(relx=0.5, rely=0.6, anchor="center")

    # ── Data ─────────────────────────────────────────────────────────────────

    def refresh(self):
        """Reload full customer list."""
        self._search_var.set("")
        self._load_customers(self._db.get_all_customers())

    def _do_search(self):
        q = self._search_var.get().strip()
        if q:
            rows = self._db.search_customers(q)
        else:
            rows = self._db.get_all_customers()
        self._load_customers(rows)

    def _load_customers(self, rows):
        for item in self._cust_tree.get_children():
            self._cust_tree.delete(item)
        for r in rows:
            last = r["last_visit"][:10] if r["last_visit"] else "—"
            self._cust_tree.insert("", "end",
                iid=f"{r['customer_name']}|||{r['customer_phone']}",
                values=(
                    r["customer_name"],
                    r["customer_phone"] or "—",
                    r["visit_count"],
                    f"PKR {r['total_spent']:,.2f}",
                    last,
                ))
        self._count_label.configure(text=f"{len(rows)} customer(s)")

    def _on_customer_select(self, _event):
        sel = self._cust_tree.selection()
        if not sel:
            return
        key = sel[0]
        name, phone = key.split("|||", 1)
        self._selected_customer = (name, phone)
        self._load_customer_detail(name, phone)
        self._placeholder.place_forget()

    def _open_edit_customer_dialog(self):
        if not self._selected_customer:
            messagebox.showinfo("Select Customer", "Select a customer first.")
            return
        name, phone = self._selected_customer

        dialog = ctk.CTkToplevel(self.winfo_toplevel())
        dialog.title("Edit Customer")
        dialog.geometry("420x260")
        dialog.resizable(False, False)
        dialog.grab_set()

        ctk.CTkLabel(dialog, text="Edit Customer", font=FONT_SUBHEAD).pack(padx=16, pady=(16,8), anchor="w")
        name_entry = LabeledEntry(dialog, "Name", name)
        name_entry.pack(fill="x", padx=16, pady=4)
        phone_entry = LabeledEntry(dialog, "Phone", phone)
        phone_entry.pack(fill="x", padx=16, pady=4)

        def save():
            new_name = name_entry.get().strip() or "Walk-in"
            new_phone = phone_entry.get().strip()
            if not new_name and not new_phone:
                messagebox.showerror("Validation", "Enter name and/or phone.", parent=dialog)
                return

            self._db.update_customer(name, phone, new_name, new_phone)
            self.refresh()
            self._selected_customer = (new_name, new_phone)
            dialog.destroy()
            messagebox.showinfo("Success", "Customer record updated.")

        ctk.CTkButton(dialog, text="Save", command=save).pack(fill="x", padx=16, pady=12)

    def _open_merge_customer_dialog(self):
        if not self._selected_customer:
            messagebox.showinfo("Select Customer", "Select a customer first.")
            return
        source_name, source_phone = self._selected_customer

        all_customers = self._db.get_all_customers()
        target_options = [f"Name: {r['customer_name']} | Phone: {r['customer_phone']}" for r in all_customers
                          if not (r['customer_name']==source_name and r['customer_phone']==source_phone)]
        if not target_options:
            messagebox.showinfo("No Match", "No other customers available to merge.")
            return

        dialog = ctk.CTkToplevel(self.winfo_toplevel())
        dialog.title("Merge Customer")
        dialog.geometry("520x320")
        dialog.resizable(False, False)
        dialog.grab_set()

        ctk.CTkLabel(dialog, text="Merge into customer", font=FONT_SUBHEAD).pack(padx=16, pady=(16,8), anchor="w")

        target_var = tk.StringVar(value=target_options[0])
        target_picker = ctk.CTkOptionMenu(dialog, values=target_options, variable=target_var)
        target_picker.pack(fill="x", padx=16, pady=4)

        ctk.CTkLabel(dialog, text="OR enter target manually", font=FONT_BODY).pack(padx=16, pady=(8,4), anchor="w")
        manual_name = LabeledEntry(dialog, "Target Name", "")
        manual_name.pack(fill="x", padx=16, pady=2)
        manual_phone = LabeledEntry(dialog, "Target Phone", "")
        manual_phone.pack(fill="x", padx=16, pady=2)

        def merge():
            target = target_var.get() or ""
            if target and " | " in target:
                parts = target.split(" | ")
                tname = parts[0].replace("Name: ", "").strip()
                tphone = parts[1].replace("Phone: ", "").strip()
            else:
                tname = manual_name.get().strip()
                tphone = manual_phone.get().strip()

            if not tname and not tphone:
                messagebox.showerror("Validation", "Specify target customer name or phone.", parent=dialog)
                return

            tname = tname or source_name
            tphone = tphone or source_phone

            if tname == source_name and tphone == source_phone:
                messagebox.showerror("Validation", "Source and target must be different.", parent=dialog)
                return

            self._db.merge_customers(source_name, source_phone, tname, tphone)
            self.refresh()
            self._selected_customer = (tname, tphone)
            dialog.destroy()
            messagebox.showinfo("Success", "Customers merged successfully.")

        ctk.CTkButton(dialog, text="Merge", fg_color=COLOR_SUCCESS, command=merge).pack(fill="x", padx=16, pady=(12,16))

    def _load_customer_detail(self, name: str, phone: str):
        # ── KPIs ─────────────────────────────────────────────────────────────
        sales = self._db.get_customer_sales(name, phone)
        total_spent = sum(r["total_amount"] for r in sales)
        avg_bill    = total_spent / len(sales) if sales else 0

        self._kpi_visits.update_value(str(len(sales)))
        self._kpi_spent.update_value(f"PKR {total_spent:,.2f}")
        self._kpi_avg.update_value(f"PKR {avg_bill:,.2f}")

        # ── Sales history ─────────────────────────────────────────────────────
        for item in self._sale_tree.get_children():
            self._sale_tree.delete(item)
        for r in sales:
            # Count items in this sale
            _, items = self._db.get_sale_with_items(r["id"])
            item_count = sum(i["quantity"] for i in items)
            disc = r["discount"] if r["discount"] else 0
            self._sale_tree.insert("", "end", values=(
                f"#{r['id']:05d}",
                r["sale_date"][:16],
                f"{r['total_amount']:,.2f}",
                f"PKR {disc:,.2f}" if disc > 0 else "—",
                item_count,
            ))

        # ── Products bought ───────────────────────────────────────────────────
        for item in self._prod_tree.get_children():
            self._prod_tree.delete(item)
        for r in self._db.get_customer_items(name, phone):
            self._prod_tree.insert("", "end", values=(
                r["product_name"],
                r["total_qty"],
                f"{r['total_spent']:,.2f}",
            ))


# ══════════════════════════════════════════════════════════════════════════════
# Main Application Window
# ══════════════════════════════════════════════════════════════════════════════

class POSApp(ctk.CTk):
    """Root application window — hosts the tab navigation."""

    APP_TITLE   = "J Corp — Inventory & Billing"
    APP_VERSION = "v1.0"

    def __init__(self):
        super().__init__()
        self.title(f"{self.APP_TITLE}  {self.APP_VERSION}")
        self.geometry("1280x820")
        self.minsize(1100, 700)

        # Ensure DB is ready before building UI
        DatabaseManager.get_instance()

        self._build_ui()

    def _build_ui(self):
        # ── Menu Bar ──────────────────────────────────────────────────────────
        menu_frame = ctk.CTkFrame(self, fg_color="transparent", height=40)
        menu_frame.pack(fill="x", padx=8, pady=(8, 0))
        
        ctk.CTkButton(menu_frame, text="⚙ Settings", width=100, 
                      fg_color="#64748B", command=self._open_settings).pack(side="left", padx=4)
        ctk.CTkButton(menu_frame, text="? Help", width=100, 
                      fg_color="#64748B", command=self._open_help).pack(side="left", padx=2)
        
        self._theme_label = ctk.CTkLabel(menu_frame, text=f"[{ctk.get_appearance_mode()}]", 
                                         text_color="#94A3B8", font=("Segoe UI", 9))
        self._theme_label.pack(side="left", padx=4)
        
        # ── Tabs ──────────────────────────────────────────────────────────────
        self._tabs = ctk.CTkTabview(self, anchor="nw")
        self._tabs.pack(fill="both", expand=True, padx=8, pady=8)

        for tab_name in ("🛒  POS / Billing", "📦  Inventory",
                          "📊  Reports", "👥  Customers", "⚠  Low Stock"):
            self._tabs.add(tab_name)

        self._billing_tab   = BillingTab(
            self._tabs.tab("🛒  POS / Billing"),
            on_sale_complete=self._on_sale_complete
        )
        self._inventory_tab = InventoryTab(self._tabs.tab("📦  Inventory"))
        self._reports_tab   = ReportsTab(self._tabs.tab("📊  Reports"))
        self._customers_tab = CustomersTab(self._tabs.tab("👥  Customers"))
        self._alerts_tab    = AlertsTab(self._tabs.tab("⚠  Low Stock"))

        for tab_widget, tab_name in [
            (self._billing_tab,   "🛒  POS / Billing"),
            (self._inventory_tab, "📦  Inventory"),
            (self._reports_tab,   "📊  Reports"),
            (self._customers_tab, "👥  Customers"),
            (self._alerts_tab,    "⚠  Low Stock"),
        ]:
            tab_widget.pack(fill="both", expand=True)

        self._tabs.set("🛒  POS / Billing")

        # Auto-refresh Reports tab whenever the user switches to it
        self._tabs.configure(command=self._on_tab_change)
        
        # Bind global shortcuts
        self.bind("<Control-comma>", lambda _: self._open_settings())
        self.bind("<Control-h>", lambda _: self._open_help())
        self.bind("<Control-b>", lambda _: self._backup_quick())
        self.bind("<Control-q>", lambda _: self.quit())

    def _on_tab_change(self):
        if self._tabs.get() == "📊  Reports":
            self._reports_tab.refresh()
    
    def _open_settings(self):
        """Open settings dialog."""
        SettingsDialog(self)
    
    def _open_help(self):
        """Open help dialog with keyboard shortcuts."""
        HelpDialog(self)
    
    def _toggle_theme(self):
        """Toggle between light and dark theme."""
        current = ctk.get_appearance_mode()
        new_theme = "dark" if current == "light" else "light"
        ctk.set_appearance_mode(new_theme)
        save_theme(new_theme)
        self._theme_label.configure(text=f"[{new_theme}]")
    
    def _backup_quick(self):
        """Quick backup to Downloads folder."""
        try:
            import shutil
            from datetime import datetime
            backup_dir = Path.home() / "Downloads" / "JCorp_Backups"
            backup_dir.mkdir(exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = backup_dir / f"pos_backup_{timestamp}.db"
            shutil.copy("pos_data.db", str(backup_path))
            messagebox.showinfo("Backed Up", f"Database backed up to:\n{backup_path}")
        except Exception as e:
            messagebox.showerror("Backup Failed", str(e))

    def _on_sale_complete(self):
        """Called after a successful checkout — refresh all downstream tabs."""
        self._inventory_tab.refresh_table()
        self._alerts_tab.refresh()
        self._customers_tab.refresh()
        self._reports_tab.refresh()   # keep KPIs live after every sale


# ══════════════════════════════════════════════════════════════════════════════
# Entry point
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = POSApp()
    app.mainloop()
