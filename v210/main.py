import multiprocessing
import sys


def _create_app_mutex():
    """Register a named Windows mutex so the installer can detect a running instance."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            return ctypes.windll.kernel32.CreateMutexW(None, False, "SonicWallToolMutex")
        except Exception:
            pass
    return None


def main():
    # Required for PyInstaller builds using ProcessPoolExecutor on Windows/macOS
    multiprocessing.freeze_support()
    app_mutex = _create_app_mutex()

    try:
        from tkinterdnd2 import TkinterDnD
        root = TkinterDnD.Tk()
        dnd_enabled = True
    except Exception:
        import tkinter as tk
        root = tk.Tk()
        dnd_enabled = False

    from sonicwall_tool.ui.app import SonicToolApp
    app = SonicToolApp(root, dnd_enabled=dnd_enabled)
    root.mainloop()
    return app_mutex


if __name__ == "__main__":
    main()