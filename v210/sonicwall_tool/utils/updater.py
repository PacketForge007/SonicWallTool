import ctypes
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import messagebox, ttk
import requests

from sonicwall_tool.config import APP_NAME, GITHUB_RELEASE_API, VERSION
from sonicwall_tool.core.common import version_tuple

_update_executor = ThreadPoolExecutor(max_workers=1)


def _select_platform_asset(assets):
    """Pick the appropriate GitHub release binary/installer for the current OS."""
    if sys.platform.startswith("win"):
        for asset in assets:
            name = asset.get("name", "")
            if name == "SonicInstaller.exe" or (
                name.startswith("SonicWallTool_v")
                and (name.endswith("_Installer.exe") or name.endswith("_Setup.exe"))
            ):
                return asset["name"], asset["browser_download_url"]
        for asset in assets:
            name = asset.get("name", "")
            if (
                name.startswith("SonicWallTool_v")
                and name.endswith(".exe")
                and "Installer" not in name
                and "Updater" not in name
            ):
                return asset["name"], asset["browser_download_url"]

    elif sys.platform == "darwin":
        for asset in assets:
            name = asset.get("name", "")
            if name.startswith("SonicWallTool_v") and name.endswith(".dmg"):
                return asset["name"], asset["browser_download_url"]

    else:
        for asset in assets:
            name = asset.get("name", "")
            if name.startswith("SonicWallTool_v") and (
                name.endswith("_linux") or name.endswith(".AppImage")
            ):
                return asset["name"], asset["browser_download_url"]

    return None, None


class _DownloadProgressDialog:
    """Modal progress window for downloading updates on the main Tkinter thread."""

    def __init__(self, parent, version_str):
        self.cancelled = False
        self.win = tk.Toplevel(parent)
        self.win.title(f"Updating {APP_NAME}")
        self.win.geometry("440x170")
        self.win.resizable(False, False)
        self.win.transient(parent)
        self.win.grab_set()
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)

        ttk.Label(
            self.win,
            text=f"Downloading {APP_NAME} v{version_str}...",
            font=("Segoe UI", 10),
        ).pack(pady=(15, 8))

        self.progress = ttk.Progressbar(
            self.win, length=390, mode="determinate", maximum=100
        )
        self.progress.pack(pady=5)

        self.status_lbl = ttk.Label(self.win, text="Connecting...")
        self.status_lbl.pack(pady=5)

        ttk.Button(self.win, text="Cancel", command=self.cancel).pack(pady=(4, 10))

    def cancel(self):
        self.cancelled = True
        self.status_lbl.config(text="Cancelling...")

    def update_state(self, percent, status_text):
        if self.win.winfo_exists():
            self.progress["value"] = percent
            self.status_lbl.config(text=status_text)

    def close(self):
        if self.win.winfo_exists():
            self.win.grab_release()
            self.win.destroy()


def _install_downloaded_update(download_path, root, on_failure):
    """Apply the downloaded update according to OS conventions."""
    try:
        if sys.platform.startswith("win"):
            filename_lower = os.path.basename(download_path).lower()
            is_installer = filename_lower == "sonicinstaller.exe" or filename_lower.endswith(
                ("_installer.exe", "_setup.exe")
            )

            if is_installer:
                flags = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART"
                result = ctypes.windll.shell32.ShellExecuteW(
                    None, "runas", download_path, flags, None, 1
                )
                if result <= 32:
                    raise RuntimeError(
                        "Installer was cancelled or administrator permission was denied."
                    )
                root.destroy()
                os._exit(0)
            else:
                current_exe = os.path.abspath(sys.executable)
                bat_path = os.path.join(tempfile.gettempdir(), "sonicwall_update.bat")
                with open(bat_path, "w", encoding="utf-8") as f:
                    f.write(
                        f"@echo off\n"
                        f"timeout /t 2 /nobreak >nul\n"
                        f'move /y "{download_path}" "{current_exe}"\n'
                        f'start "" "{current_exe}"\n'
                        f'del "%~f0"\n'
                    )
                subprocess.Popen(
                    ["cmd.exe", "/c", bat_path],
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                root.destroy()
                os._exit(0)

        elif sys.platform == "darwin":
            subprocess.Popen(["open", download_path])
            messagebox.showinfo(
                "Installer Opened",
                f"The update image was downloaded to:\n{download_path}\n\n"
                "Drag SonicWallTool into your Applications folder to finish updating.",
            )
            on_failure()

        else:
            if getattr(sys, "frozen", False):
                current_bin = os.path.abspath(sys.executable)
                st = os.stat(current_bin)
                os.chmod(download_path, st.st_mode | stat.S_IEXEC)
                os.replace(download_path, current_bin)
                messagebox.showinfo(
                    "Update Complete",
                    f"{APP_NAME} has been updated and will now restart.",
                )
                os.execv(current_bin, [current_bin] + sys.argv[1:])
            else:
                messagebox.showinfo(
                    "Download Complete",
                    f"Updated binary saved to:\n{download_path}",
                )
                on_failure()

    except Exception as exc:
        messagebox.showerror("Update Failed", str(exc))
        on_failure()


def _start_download_and_install(
    latest_version, asset_name, download_url, root, file_menu, exit_menu_index
):
    file_menu.entryconfig(exit_menu_index, state="disabled")
    dialog = _DownloadProgressDialog(root, latest_version)

    def restore_exit():
        try:
            file_menu.entryconfig(exit_menu_index, state="normal")
        except Exception:
            pass

    target_dir = (
        os.path.join(os.path.expanduser("~"), "Downloads")
        if sys.platform == "darwin"
        else tempfile.gettempdir()
    )
    os.makedirs(target_dir, exist_ok=True)
    dst_path = os.path.join(target_dir, asset_name)

    def worker():
        try:
            response = requests.get(download_url, stream=True, timeout=60)
            response.raise_for_status()
            total = int(response.headers.get("content-length", 0))
            downloaded = 0
            start_time = time.time()

            with open(dst_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=1024 * 256):
                    if dialog.cancelled:
                        raise RuntimeError("Update cancelled by user.")
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        elapsed = max(time.time() - start_time, 0.001)
                        speed_mb = (downloaded / (1024 * 1024)) / elapsed
                        pct = int((downloaded / total) * 100) if total else 0
                        status = f"{pct}% ({speed_mb:.1f} MB/s)"
                        root.after(0, dialog.update_state, pct, status)

            def finish():
                dialog.close()
                _install_downloaded_update(dst_path, root, restore_exit)

            root.after(0, finish)

        except Exception as exc:
            if os.path.exists(dst_path):
                try:
                    os.remove(dst_path)
                except Exception:
                    pass

            def abort():
                dialog.close()
                if "cancelled" not in str(exc).lower():
                    messagebox.showerror("Update Failed", str(exc))
                restore_exit()

            root.after(0, abort)

    threading.Thread(target=worker, daemon=True).start()


def check_for_updates(root, file_menu, exit_menu_index, auto=False):
    """Non-blocking GitHub release check using ThreadPoolExecutor."""

    def fetch_release():
        response = requests.get(GITHUB_RELEASE_API, timeout=10)
        response.raise_for_status()
        release = response.json()
        latest_version = release["tag_name"].lstrip("v")
        asset_name, download_url = _select_platform_asset(release.get("assets", []))
        if not download_url:
            raise RuntimeError(
                f"No compatible release asset found for platform '{sys.platform}'."
            )
        return latest_version, asset_name, download_url

    future = _update_executor.submit(fetch_release)

    def poll_result():
        if not future.done():
            root.after(150, poll_result)
            return

        try:
            latest_version, asset_name, download_url = future.result()
        except Exception as exc:
            if not auto:
                messagebox.showerror("Update Check Failed", str(exc))
            return

        if version_tuple(latest_version) > version_tuple(VERSION):
            answer = (
                True
                if auto
                else messagebox.askyesno(
                    "Update Available",
                    f"Version {latest_version} is available.\nUpdate now?",
                )
            )
            if answer:
                _start_download_and_install(
                    latest_version,
                    asset_name,
                    download_url,
                    root,
                    file_menu,
                    exit_menu_index,
                )
        else:
            if not auto:
                messagebox.showinfo(
                    "No Update", "You already have the latest version."
                )

    root.after(150, poll_result)