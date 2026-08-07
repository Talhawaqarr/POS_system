import tkinter as tk
import customtkinter as ctk

root = ctk.CTk()
print('root type', type(root))
print('root bind_all attr', root.bind_all)

frame = ctk.CTkFrame(root)
frame.pack()
print('frame type', type(frame))
print('frame bind_all attr', frame.bind_all)

print('root.winfo_toplevel()', type(frame.winfo_toplevel()))

root.destroy()
