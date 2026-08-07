import tkinter as tk
from main import BillingTab

root = tk.Tk()
billing = BillingTab(root)
billing.pack(fill='both', expand=True)
root.update()

billing._focus_search()
root.update()
print('start focus:', root.focus_get())

# Move focus forward through the first few elements
for i in range(4):
    root.event_generate('<Tab>')
    root.update()
    print(f'after Tab {i+1}:', root.focus_get())

# Now go back with Shift-Tab
root.event_generate('<Shift-Tab>')
root.update()
print('after Shift-Tab:', root.focus_get())

root.destroy()
