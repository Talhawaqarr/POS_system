# JCorp POS System - Enhanced Edition

> **Professional Point-of-Sale & Inventory Management System**  
> Built with CustomTkinter | SQLite | Python 3.9+

## 🎯 Overview

Your POS system has been significantly enhanced with **10 major new features** that improve usability, data management, and business operations.

## ✨ What's New

### 1️⃣ **Dark/Light Theme Toggle**
- Save your preferred theme (light/dark mode)
- Theme preference persists between sessions
- One-click toggle with visual indicator
- Perfect for different lighting conditions
- **Keyboard Shortcut**: `Ctrl+Comma` → Settings

### 2️⃣ **Settings Panel**
Access via: **⚙ Settings** button or `Ctrl+Comma`

**General Tab:**
- Switch between light and dark theme

**Receipt Tab:**
- Customize shop name
- Set business address
- Add tax ID/NTN
- Custom footer message for receipts
- All settings saved to database

**Database Tab:**
- **Backup Now** - Quick backup to Downloads
- **Restore from Backup** - Recover from backup files
- **Clear Old Records** - Archive sales older than 90 days

### 3️⃣ **Help & Keyboard Shortcuts**
Access via: **? Help** button or `Ctrl+H`

Comprehensive guide including:
- Keyboard shortcuts for each tab
- Power user tips & tricks
- Workflow optimization hints
- Complete feature documentation

### 4️⃣ **Bulk Product Import**
**Button:** 📥 Bulk Import (in Inventory tab)

Import multiple products at once from CSV:
```csv
name,category,cost,price,stock
A4 Paper Ream,Stationery,150.00,200.00,100
Ballpoint Pen Set,Stationery,50.00,80.00,250
USB-C Cable,Electronics,200.00,350.00,50
```

Features:
- Validates all input data
- Shows detailed error report
- Prevents cost > price errors
- Batch import saves hours of manual entry

### 5️⃣ **Payment Method Tracking**
Before checkout, select payment method:
- 💵 **Cash**
- 💳 **Card**
- ✓ **Check**
- 📱 **Mobile Money**

Payment method appears in:
- Sale receipt
- Database record
- Future analytics reports

### 6️⃣ **Returns & Refunds Tab**
New dedicated tab: **🔄 Returns**

Track all returns with:
- Sale reference number
- Product name & quantity
- Return reason
- Refund amount
- Status (Pending/Completed)
- Search & filter capabilities

### 7️⃣ **Database Backup & Restore**

**Quick Backup:** `Ctrl+B`
- Saves to `~/Downloads/JCorp_Backups/`
- Timestamped filename: `pos_backup_20260319_153045.db`
- One-click restore via Settings

**Manual Backup:**
1. Open Settings (`Ctrl+Comma`)
2. Go to Database tab
3. Click "Backup Database Now"
4. Choose save location

### 8️⃣ **Menu Bar**
Quick access buttons:
- **⚙ Settings** - Open configuration panel
- **? Help** - View keyboard shortcuts
- **📋 Theme** - Toggle light/dark mode
- **[light]/[dark]** - Current theme indicator

### 9️⃣ **Global Keyboard Shortcuts**
```
Ctrl+Comma  →  Open Settings
Ctrl+H      →  Open Help & Shortcuts
Ctrl+B      →  Quick Backup
Ctrl+Q      →  Quit Application
F12         →  Checkout (Billing tab)
```

### 🔟 **Enhanced UI/UX**
- Professional menu bar
- Persistent theme preference
- Better visual organization
- Consistent color scheme
- Intuitive dialogs & workflows

---

## 🚀 Getting Started

### First-Time Setup
1. Run the migration: `python migrate.py`
2. Start the app: `python main.py` or use `run_pos.bat`
3. Go to **Settings** (`Ctrl+Comma`) to configure:
   - Select your preferred theme
   - Set shop name, address, tax ID
   - Configure receipt footer

### Quick Tips
- **First product?** Use **📥 Bulk Import** to add multiple products from CSV
- **Dark mode?** Click **📋 Theme** button or press `Ctrl+Comma` → General Tab
- **Need help?** Press `Ctrl+H` to see all shortcuts
- **Backup data?** Press `Ctrl+B` regularly

---

## 📊 Tab Overview

| Tab | Purpose | Key Features |
|-----|---------|--------------|
| 🛒 **POS/Billing** | Process sales | F12 to checkout, payment methods, customer info |
| 📦 **Inventory** | Manage products | Add/Edit/Delete, bulk import, search |
| 📊 **Reports** | Analytics | Revenue, profit, bestsellers, daily charts |
| 👥 **Customers** | Customer data | Purchase history, total spent, visit count |
| 🔄 **Returns** | Track refunds | Returns log, refund amounts, status |
| ⚠️ **Low Stock** | Alert system | Products below threshold, restocking priority |

---

## 💾 Database Schema Updates

### New Tables

**`returns` table:**
```sql
id              - Unique ID
sale_id         - Reference to sale
product_name    - What was returned
quantity        - How many units
reason          - Why it was returned
refund_amount   - Refund given (PKR)
status          - pending/completed
created_at      - When recorded
notes           - Additional info
```

**`settings` table:**
```sql
id              - Unique ID
key             - Setting name (e.g., "receipt_config")
value           - JSON value
updated_at      - Last modified
```

### Updated Columns
- `sales.payment_method` - NEW: Cash/Card/Check/Mobile Money

---

## 🔄 Workflow Examples

### Example 1: Bulk Add 50 Products
1. Create CSV file with 50 products
2. Go to **📦 Inventory** tab
3. Click **📥 Bulk Import**
4. Select your CSV file
5. Review results - products added instantly!

### Example 2: Process a Return
1. Customer brings defective item with receipt
2. Go to **🔄 Returns** tab
3. Click **＋ New Return**
4. Enter sale #, product, quantity, reason
5. Enter refund amount
6. Done! Inventory & refund recorded

### Example 3: Setup Dark Mode
1. Click **📋 Theme** button OR press `Ctrl+Comma`
2. Select "dark" in General tab
3. Theme persists automatically!

### Example 4: Backup Important Data
1. Press `Ctrl+B` for quick backup
2. OR go to Settings → Database tab → "Backup Database Now"
3. File saved with timestamp
4. Keep safe copy in cloud

---

## 🎨 Customization

### Receipt Customization
Settings → Receipt Tab:
- Shop Name: "Your Business Name"
- Address: "City, Province"
- Tax ID: "12345-123-1234567"
- Footer: "Thank you for your business!"

Changes appear on all receipts immediately.

---

## ⚙️ Advanced Features

### CSV Import Validation
The system validates:
- ✅ Required fields (name, category)
- ✅ Numeric values (cost, price, stock)
- ✅ Price logic (selling > cost)
- ✅ Positive quantities

Errors are reported with line numbers for easy fixing.

### Payment Analytics (Ready)
Payment methods are recorded for future:
- Revenue by payment type
- Cash vs Card analysis
- Payment method trends

### Database Maintenance
Clean up old data:
Settings → Database Tab → "Clear Old Records"
- Removes sales older than 90 days
- Frees database space
- Keeps current data intact

---

## 📝 Migration Note

When upgrading from previous version:
1. Backup your current database: `python migrate.py` (auto-backs up)
2. Run migration: `python migrate.py`
3. Verification shows: ✅ All tables created
4. Start app normally: `python main.py`

**No data loss!** All existing data preserved.

---

## 🐛 Troubleshooting

**Q: Settings not saving?**
- Restart the app - settings saved to database
- Check file permissions in settings folder

**Q: CSV import failing?**
- Verify format: `name,category,cost,price,stock`
- Check for missing commas or quotes
- See error details in import dialog

**Q: Theme not persisting?**
- Theme file stored at: `~/.jcorp_pos_theme.json`
- Check folder permissions
- Restart app if needed

**Q: Backup fails?**
- Ensure Downloads folder exists
- Check disk space
- Verify folder permissions

---

## 📞 Support

For issues or questions:
1. Check **Help** dialog (`Ctrl+H`)
2. Review **IMPROVEMENTS.md** for detailed feature list
3. Check keyboard shortcut cheat sheet
4. Verify database integrity via Settings

---

## 📋 Version History

**v1.0** - March 19, 2026
- ✨ Added 10 major features
- 🎨 Theme support (light/dark)
- 💾 Backup & restore system
- 🔄 Returns & refunds tracking
- 📥 Bulk CSV import
- 💳 Payment method tracking
- ⚙️ Settings & configuration
- 📖 Help & shortcuts guide
- 🌐 Global keyboard bindings
- ✅ Database migrations

---

## 🎯 Next Steps

Recommended setup:
1. ✅ Run migration
2. ✅ Choose theme
3. ✅ Configure receipt settings
4. ✅ Import initial products (CSV)
5. ✅ Setup backups
6. ✅ Refer to Help (`Ctrl+H`)

Happy selling! 🎉

---

*Built with ❤️ using Python, CustomTkinter & SQLite*

