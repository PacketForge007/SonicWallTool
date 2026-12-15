import os
import subprocess
import sys
import tkinter as tk


def get_resource_path(relative_path):
    """Resolve resource paths in both source runs and PyInstaller bundles."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidate = os.path.join(meipass, relative_path)
            if os.path.exists(candidate):
                return candidate
        base_dir = os.path.dirname(sys.executable)
    else:
        # Project root (parent of sonicwall_tool/)
        base_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..")
        )
    return os.path.join(base_dir, relative_path)


def get_app_data_dir(app_name="SonicWallTool"):
    """Return a writable OS-native user configuration directory."""
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(
            os.path.expanduser("~"), ".config"
        )

    app_dir = os.path.join(base, app_name)
    os.makedirs(app_dir, exist_ok=True)
    return app_dir


def open_folder(path):
    """Open a directory in the OS file manager (Explorer, Finder, or Linux file manager)."""
    if not path or not os.path.exists(path):
        return
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


def set_window_icon(root):
    """Apply cross-platform window icon using PNG (and ICO on Windows)."""
    png_path = get_resource_path(os.path.join("assets", "Sonic.png"))
    ico_path = get_resource_path(os.path.join("assets", "Sonic.ico"))

    if os.path.exists(png_path):
        try:
            icon_img = tk.PhotoImage(file=png_path)
            root.iconphoto(True, icon_img)
            root._app_icon_ref = icon_img  # Prevent garbage collection
        except Exception:
            pass

    if sys.platform.startswith("win") and os.path.exists(ico_path):
        try:
            root.iconbitmap(ico_path)
        except Exception:
            pass