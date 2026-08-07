import customtkinter as ctk
import tkinter as tk

root = tk.Tk()
e = ctk.CTkEntry(root)
e.pack()
root.update()
print('initial focus', root.focus_get())
e.focus_set()
root.update()
print('after wrapper focus_set', root.focus_get())
e._entry.focus_set()
root.update()
print('after inner focus_set', root.focus_get())
root.destroy()
