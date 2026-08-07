import tkinter as tk
from main import BillingTab

root = tk.Tk()
root.title('BillingTab Focus Test')

billing = BillingTab(root)
billing.pack(fill='both', expand=True)

# Force focus into the first search box
billing._focus_search()
root.update()
print('initial focus:', root.focus_get())

# Simulate Tab presses and report focus changes
for i in range(5):
    root.event_generate('<Tab>')
    root.update()
    print(f'after Tab {i+1}:', root.focus_get())

root.destroy()
