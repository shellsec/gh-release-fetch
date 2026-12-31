"""Exercise the packaged button against a fixed, disposable fixture only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import tkinter as tk
import time

from tools import gui_disk_cleanup as gui
from tools import junk_cleanup as engine


def run():
    window = tk.Tk()
    window.withdraw()
    original = engine.clean
    ask, error = gui.messagebox.askyesno, gui.messagebox.showerror
    results = []
    try:
        with TemporaryDirectory(prefix="ghrf-test-") as temp:
            root = Path(temp)
            output = root/"saved"
            output.mkdir()
            held = output/"download.tmp"
            held.write_bytes(b"download")
            junk = root/"expired.tmp"
            junk.write_bytes(b"fixture")
            app = SimpleNamespace(window=window, output=tk.StringVar(value=str(output)),
                                  tasks=[], active={"output":str(output)}, closing=False)
            def isolated(profile, stop, guards, **kwargs):
                return original(root,stop,guards,plan=[engine.Rule("Fixture",root,"*.tmp",-1)])
            engine.clean = isolated
            gui.messagebox.askyesno = lambda *a, **kw: results.append(True)
            gui.messagebox.showerror = lambda *a, **kw: results.append(False)
            controller = gui.DiskCleanup(app, window, root)
            for cancel in (False,False,True):
                controller.button.invoke()
                if cancel:
                    controller.button.invoke()
                deadline = time.monotonic()+30
                while controller.busy and time.monotonic()<deadline:
                    window.update()
                    time.sleep(.01)
                if controller.busy or junk.exists() or held.read_bytes()!=b"download":
                    return 2
            return 0 if results == [True]*3 else 3
    finally:
        engine.clean = original
        gui.messagebox.askyesno, gui.messagebox.showerror = ask,error
        window.destroy()

