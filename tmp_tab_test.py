import customtkinter as ctk
import tkinter as tk

root = tk.Tk()
entries = [ctk.CTkEntry(root) for _ in range(3)]
for e in entries:
    e.pack()

root.update()
entries[0].focus_set()
root.update()
print('start', root.focus_get())
root.event_generate('<Tab>')
root.update()
print('after1', root.focus_get())
root.event_generate('<Tab>')
root.update()
print('after2', root.focus_get())
root.destroy()
