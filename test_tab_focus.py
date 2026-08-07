import tkinter as tk
from main import BillingTab

root = tk.Tk()
root.withdraw()

bt = BillingTab(root)
# Ensure widgets are created
root.update_idletasks()

# Focus first entry
id_entry = getattr(bt._id_search_entry, '_entry', bt._id_search_entry)
id_entry.focus_set()
print('initial focus:', root.focus_get())

# Simulate Tab press
id_entry.event_generate('<Tab>')
root.update_idletasks()
print('focus after Tab:', root.focus_get())

# Simulate another Tab press
root.focus_get().event_generate('<Tab>')
root.update_idletasks()
print('focus after Tab2:', root.focus_get())

root.destroy()
