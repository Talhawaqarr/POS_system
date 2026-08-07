import tkinter as tk
import customtkinter as ctk

root = tk.Tk()
e = ctk.CTkEntry(root)
print('widget class:', type(e))
print('bindtags:', e.bindtags())
print('has _entry:', hasattr(e, '_entry'))
if hasattr(e, '_entry'):
    print('inner bindtags:', e._entry.bindtags())
root.destroy()
