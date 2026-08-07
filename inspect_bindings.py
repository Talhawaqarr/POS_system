import tkinter as tk
from main import BillingTab

root = tk.Tk()
bt = BillingTab(root)
for name, w in [('id', bt._id_search_entry), ('name', bt._name_search_entry), ('cat', bt._cat_search_entry)]:
    inner = getattr(w, '_entry', None)
    print(f"{name} bindtags", w.bindtags())
    if inner:
        print(f"{name} inner bindtags", inner.bindtags())
        print(f"{name} inner tab binding", inner.bind('<Tab>'))
        print(f"{name} inner down binding", inner.bind('<Down>'))
root.destroy()
