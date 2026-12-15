import json
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from datetime import datetime

from sonicwall_tool.config import (
    ADDRESS_TEMPLATE_COLUMNS,
    ADDRESS_TEMPLATE_DATA,
    APP_NAME,
    DHCP_TEMPLATE_COLUMNS,
    DHCP_TEMPLATE_DATA,
    GROUP_TEMPLATE_COLUMNS,
    GROUP_TEMPLATE_DATA,
    SERVICE_TEMPLATE_COLUMNS,
    SERVICE_TEMPLATE_DATA,
    USER_TEMPLATE_COLUMNS,
    USER_TEMPLATE_DATA,
    VERSION,
)
from sonicwall_tool.core.addresses import process_address_file
from sonicwall_tool.core.dhcp import process_dhcp_file
from sonicwall_tool.core.groups import process_group_file
from sonicwall_tool.core.services import process_service_file
from sonicwall_tool.core.users import process_user_file
from sonicwall_tool.ui.generator_tab import GeneratorTab
from sonicwall_tool.utils.platform_utils import get_app_data_dir, set_window_icon
from sonicwall_tool.utils.updater import check_for_updates


class SonicToolApp:
    def __init__(self, root, dnd_enabled=True):
        self.root = root
        self.root.withdraw()
        self.root.title(APP_NAME)
        self.root.resizable(True, True)

        self.settings_file = os.path.join(
            get_app_data_dir(APP_NAME), "window_settings.json"
        )
        set_window_icon(self.root)

        style = ttk.Style()
        try:
            style.theme_use("default")
        except Exception:
            pass

        self._build_menubar()
        self._build_clock_bar()

        self.tabs = ttk.Notebook(self.root)
        self.tabs.pack(expand=1, fill="both")

        self.tab_registry = {}
        tab_specs = [
            (
                "Local User Generator",
                "Select Excel file for User Generation:",
                process_user_file,
                USER_TEMPLATE_COLUMNS,
                USER_TEMPLATE_DATA,
                "UserTemplate.xlsx",
            ),
            (
                "User Group Generator",
                "Select Excel file for Group Generation:",
                process_group_file,
                GROUP_TEMPLATE_COLUMNS,
                GROUP_TEMPLATE_DATA,
                "UserGroupTemplate.xlsx",
            ),
            (
                "Address Object Generator",
                "Select Excel file for Address Objects:",
                process_address_file,
                ADDRESS_TEMPLATE_COLUMNS,
                ADDRESS_TEMPLATE_DATA,
                "AddressObjectTemplate.xlsx",
            ),
            (
                "Service Object Generator",
                "Select Excel file for Service Objects:",
                process_service_file,
                SERVICE_TEMPLATE_COLUMNS,
                SERVICE_TEMPLATE_DATA,
                "ServiceObjectTemplate.xlsx",
            ),
            (
                "DHCP Static Generator",
                "Select Excel/CSV file for DHCP Static Reservations:",
                process_dhcp_file,
                DHCP_TEMPLATE_COLUMNS,
                DHCP_TEMPLATE_DATA,
                "DHCP_Static_Template.xlsx",
            ),
        ]

        for (
            title,
            prompt,
            processor_fn,
            tmpl_cols,
            tmpl_data,
            tmpl_file,
        ) in tab_specs:
            gen_tab = GeneratorTab(
                notebook=self.tabs,
                root=self.root,
                gui_dispatch=self.gui,
                tab_title=title,
                prompt_label=prompt,
                processor_fn=processor_fn,
                template_columns=tmpl_cols,
                template_data=tmpl_data,
                template_filename=tmpl_file,
                dnd_enabled=dnd_enabled,
            )
            self.tab_registry[str(gen_tab.frame)] = gen_tab

        self.gui_queue = queue.Queue()
        self.process_gui_queue()

        self.root.update_idletasks()
        self.load_window_settings()
        self.root.update_idletasks()
        self.root.deiconify()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.bind_all("<Control-f>", self.focus_log_search)
        if sys.platform == "darwin":
            self.root.bind_all("<Command-f>", self.focus_log_search)

    def _build_clock_bar(self):
        """Compact single-line bold date, time, and timezone badge."""
        clock_bar = ttk.Frame(self.root)
        clock_bar.pack(fill="x", side="top", padx=8, pady=(4, 2))

        border_frame = tk.Frame(clock_bar, bg="#94A3B8", padx=1, pady=1)
        border_frame.pack(side="right")

        self.clock_lbl = tk.Label(
            border_frame,
            text="",
            font=("Segoe UI", 9, "bold"),
            fg="#0F172A",
            bg="#FEF3C7",
            padx=10,
            pady=2,
        )
        self.clock_lbl.pack()

        self._update_clock()

    def _update_clock(self):
        """Refresh the live clock and timezone every second."""
        try:
            if not self.root.winfo_exists():
                return
        except tk.TclError:
            return

        now = datetime.now().astimezone()
        raw_tz = now.tzname() or ""
        if len(raw_tz) > 5 and " " in raw_tz:
            tz_abbr = "".join(
                word[0] for word in raw_tz.split() if word[0].isalpha()
            ).upper()
        else:
            tz_abbr = raw_tz or "LOCAL"

        offset_raw = now.strftime("%z")
        utc_offset = (
            f"UTC{offset_raw[:3]}:{offset_raw[3:]}"
            if len(offset_raw) == 5
            else ""
        )
        tz_display = f"{tz_abbr} ({utc_offset})" if utc_offset else tz_abbr

        dt_text = now.strftime("%a, %d %b %Y  %I:%M:%S %p")
        self.clock_lbl.config(text=f"{dt_text}  {tz_display}")

        self.root.after(1000, self._update_clock)

    def trigger_update_check(self):
        if any(
            getattr(tab, "is_running", False)
            for tab in self.tab_registry.values()
        ):
            messagebox.showwarning(
                "Busy",
                "Please wait for the current script generation to finish before checking for updates.",
            )
            return
        check_for_updates(
            self.root, self.file_menu, self.exit_menu_index, auto=False
        )

    def _build_menubar(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        self.file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=self.file_menu)
        self.file_menu.add_command(label="Exit", command=self.confirm_exit)
        self.exit_menu_index = 0

        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(
            label="Check for Updates",
            command=self.trigger_update_check,
        )
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self.show_about)

    def gui(self, func, *args, **kwargs):
        if threading.current_thread() is threading.main_thread():
            func(*args, **kwargs)
        else:
            self.gui_queue.put((func, args, kwargs))

    def process_gui_queue(self):
        while not self.gui_queue.empty():
            func, args, kwargs = self.gui_queue.get()
            func(*args, **kwargs)
        self.root.after(100, self.process_gui_queue)

    def focus_log_search(self, event=None):
        selected_widget_name = self.tabs.select()
        tab = self.tab_registry.get(selected_widget_name)
        if tab:
            tab.focus_search()
        return "break"

    def center_window(self, width, height):
        self.root.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = max((screen_width - width) // 2, 0)
        y = max((screen_height - height) // 2, 0)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def load_window_settings(self):
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, "r", encoding="utf-8") as f:
                    settings = json.load(f)
                geometry = settings.get("geometry")
                if geometry:
                    self.root.geometry(geometry)
                    self.root.update_idletasks()
                    return
            except Exception:
                pass

        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        self.center_window(int(screen_width * 0.80), int(screen_height * 0.80))

    def save_window_settings(self):
        if self.root.state() == "normal":
            settings = {"geometry": self.root.geometry()}
            try:
                with open(self.settings_file, "w", encoding="utf-8") as f:
                    json.dump(settings, f)
            except Exception:
                pass

    def confirm_exit(self):
        if messagebox.askyesno("Exit", "Are you sure you want to exit?"):
            self.on_close()

    def show_about(self):
        messagebox.showinfo(
            "About",
            f"{APP_NAME}\n\nVersion: {VERSION}\n\nDeveloped for internal use only.",
        )

    def on_close(self):
        self.save_window_settings()
        self.root.destroy()