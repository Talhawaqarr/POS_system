import tkinter as tk
from main import BillingTab

root = tk.Tk()
billing = BillingTab(root)
billing.pack(fill='both', expand=True)
root.update()

print('id inner bind:', billing._id_search_entry._entry.bind('<Tab>'))
print('name inner bind:', billing._name_search_entry._entry.bind('<Tab>'))
print('cat inner bind:', billing._cat_search_entry._entry.bind('<Tab>'))

root.destroy()
