"""Exercise Tk selection, keyboard shortcut and menu callbacks without touching OS clipboard."""
def run():
    import tkinter as tk
    from tkinter import ttk
    from tools.gui_copy import CopyMenu, project, select_target
    root = tk.Tk()
    root.geometry("300x170+0+0")
    try:
        table = ttk.Treeview(root)
        table.pack()
        values = [project("marktext/marktext", name="MarkText（Markdown）"),
                  project("MarkText/MarkText"), project(identifier="ext-id"),
                  project(identifier="store-id")]
        for i in range(len(values)):
            table.insert("", "end", iid=str(i))
        output = []
        table.clipboard_clear = output.clear
        table.clipboard_append = output.append
        copier = CopyMenu(table, lambda i: values[int(i)])
        root.update()
        table.selection_set(table.get_children())
        select_target(table, "1")
        table.focus_force()
        root.update()
        table.event_generate("<Control-c>")
        if output != ["marktext/marktext\next-id\nstore-id"]:
            return 2
        menu = tk.Menu(root, tearoff=False)
        copier.populate(menu)
        menu.invoke("end")
        if output != ["https://github.com/marktext/marktext/releases"]:
            return 3
        select_target(table, "0")
        table.selection_set("0")
        copier.actions()[1][1]()
        if output != ["MarkText"]:
            return 4
        select_target(table, "2")
        table.event_generate("<Control-c>")
        return 0 if output == ["ext-id"] else 5
    finally:
        root.destroy()
