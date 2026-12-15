import os
import threading
import tkinter as tk
from tkinter import END, Text, filedialog, messagebox, ttk

from sonicwall_tool.ui.treeview_helper import TreeviewController
from sonicwall_tool.utils.file_exporter import export_template
from sonicwall_tool.utils.platform_utils import open_folder
from sonicwall_tool.workers.batch_processor import run_parallel_batch


class GeneratorTab:
    """Reusable tab widget for all five SonicWall CLI script generators."""

    def __init__(
        self,
        notebook,
        root,
        gui_dispatch,
        tab_title,
        prompt_label,
        processor_fn,
        template_columns,
        template_data,
        template_filename,
        dnd_enabled=True,
    ):
        self.root = root
        self.gui = gui_dispatch
        self.processor_fn = processor_fn
        self.template_columns = template_columns
        self.template_data = template_data
        self.template_filename = template_filename

        self.files = []
        self.is_running = False
        self.stop_event = threading.Event()
        self.search_state = {"matches": [], "current": -1}

        self.frame = ttk.Frame(notebook)
        notebook.add(self.frame, text=tab_title)

        self._build_ui(prompt_label, dnd_enabled)

    def _build_ui(self, prompt_label, dnd_enabled):
        tab = self.frame
        ttk.Label(tab, text=prompt_label).grid(
            row=0, column=0, sticky="w", padx=5, pady=5
        )

        # ===== Treeview Frame =====
        tree_frame = ttk.Frame(tab)
        tree_frame.grid(row=0, column=1, padx=5, pady=5, sticky="nsew")

        columns = ("filename", "path")
        self.tree = ttk.Treeview(
            tree_frame,
            columns=columns,
            show="headings",
            height=6,
            selectmode="extended",
        )
        self.tree.heading("filename", text="File Name")
        self.tree.heading("path", text="Full Path")
        self.tree.column("filename", width=180, anchor="w")
        self.tree.column("path", width=650, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")

        tree_vscroll = ttk.Scrollbar(
            tree_frame, orient="vertical", command=self.tree.yview
        )
        tree_vscroll.grid(row=0, column=1, sticky="ns")

        tree_hscroll = ttk.Scrollbar(
            tree_frame, orient="horizontal", command=self.tree.xview
        )
        tree_hscroll.grid(row=1, column=0, sticky="ew")

        self.tree.configure(
            yscrollcommand=tree_vscroll.set, xscrollcommand=tree_hscroll.set
        )
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)

        self.tree_controller = TreeviewController(
            self.tree, self.remove_selected_files
        )

        if dnd_enabled:
            try:
                from tkinterdnd2 import DND_FILES

                tab.drop_target_register(DND_FILES)
                tab.dnd_bind(
                    "<<Drop>>",
                    lambda e: self.import_files(self.root.tk.splitlist(e.data)),
                )
            except Exception:
                pass

        # ===== File Action Buttons =====
        file_btn_frame = ttk.Frame(tab)
        file_btn_frame.grid(row=0, column=3, padx=(10, 5), pady=5, sticky="ns")

        self.add_btn = ttk.Button(
            file_btn_frame, text="➕  Add Files", command=self.add_files
        )
        self.add_btn.pack(fill="x", pady=(0, 10))

        self.remove_btn = ttk.Button(
            file_btn_frame,
            text="➖ Remove Selected",
            command=self.remove_selected_files,
        )
        self.remove_btn.pack(fill="x", pady=(0, 10))

        self.clear_btn = ttk.Button(
            file_btn_frame, text="❌  Clear All", command=self.clear_files
        )
        self.clear_btn.pack(fill="x")

        self.count_label = ttk.Label(
            file_btn_frame,
            text="Files Imported: 0",
            font=("Segoe UI", 9, "bold"),
        )
        self.count_label.pack(pady=(15, 0))

        # ===== Output Folder =====
        ttk.Label(tab, text="Select output folder:").grid(
            row=2, column=0, sticky="w", padx=5, pady=5
        )
        self.entry_output = ttk.Entry(tab, width=60)
        self.entry_output.grid(row=2, column=1, padx=5, pady=5, sticky="ew")

        self.browse_btn = ttk.Button(
            tab, text="📁 Browse", command=self.browse_output
        )
        self.browse_btn.grid(row=2, column=3, padx=5)

        # ===== Logs & Search Bar =====
        log_header = ttk.Frame(tab)
        log_header.grid(
            row=3, column=0, columnspan=4, sticky="ew", padx=5, pady=(5, 0)
        )
        ttk.Label(log_header, text="Logs:").pack(side="left")
        ttk.Frame(log_header).pack(side="left", expand=True, fill="x")
        ttk.Label(log_header, text="Search in Logs:").pack(side="left")

        log_frame = ttk.Frame(tab)
        log_frame.grid(
            row=4, column=1, columnspan=3, padx=5, pady=5, sticky="nsew"
        )

        self.txt_log = Text(log_frame, height=18, wrap="none")
        self.txt_log.tag_configure(
            "search_match", background="yellow", foreground="black"
        )
        self.txt_log.tag_configure(
            "current_match", background="orange", foreground="black"
        )
        self.txt_log.grid(row=0, column=0, sticky="nsew")

        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(
            log_header, textvariable=self.search_var, width=25
        )
        self.search_entry.pack(side="left", padx=(5, 5))

        self.match_label = ttk.Label(log_header, text="0 / 0")
        self.match_label.pack(side="left", padx=(8, 0))

        self.prev_btn = ttk.Button(
            log_header,
            text="Previous",
            width=10,
            command=self.goto_previous_match,
        )
        self.prev_btn.pack(side="left", padx=(0, 2))

        self.next_btn = ttk.Button(
            log_header, text="Next", width=8, command=self.goto_next_match
        )
        self.next_btn.pack(side="left")

        self.search_var.trace_add(
            "write", lambda *args: self.highlight_log_matches()
        )
        self.search_entry.bind(
            "<Return>", lambda e: (self.goto_next_match(), "break")[-1]
        )
        self.search_entry.bind(
            "<Shift-Return>", lambda e: (self.goto_previous_match(), "break")[-1]
        )
        self.search_entry.bind(
            "<F3>", lambda e: (self.goto_next_match(), "break")[-1]
        )
        self.search_entry.bind(
            "<Shift-F3>", lambda e: (self.goto_previous_match(), "break")[-1]
        )

        log_vscroll = ttk.Scrollbar(
            log_frame, orient="vertical", command=self.txt_log.yview
        )
        log_vscroll.grid(row=0, column=1, sticky="ns")

        log_hscroll = ttk.Scrollbar(
            log_frame, orient="horizontal", command=self.txt_log.xview
        )
        log_hscroll.grid(row=1, column=0, sticky="ew")

        self.txt_log.configure(
            yscrollcommand=log_vscroll.set, xscrollcommand=log_hscroll.set
        )
        log_frame.grid_rowconfigure(0, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)

        # ===== Status & Progress Bar =====
        ttk.Label(tab, text="Status:").grid(
            row=5, column=0, sticky="w", padx=5, pady=(0, 5)
        )
        self.status_label = ttk.Label(tab, text="Ready")
        self.status_label.grid(row=5, column=1, sticky="w", padx=5, pady=(0, 5))

        self.progress = ttk.Progressbar(
            tab, orient="horizontal", mode="determinate", length=300
        )
        self.progress.grid(
            row=6, column=1, columnspan=2, sticky="ew", padx=5, pady=(0, 5)
        )

        # ===== Bottom Action Buttons =====
        btn_frame = ttk.Frame(tab)
        btn_frame.grid(row=7, column=1, columnspan=2, pady=10)

        self.generate_btn = ttk.Button(
            btn_frame, text="▶ Generate Script", command=self.start_generation
        )
        self.generate_btn.grid(row=0, column=0, padx=5)

        self.stop_btn = ttk.Button(
            btn_frame,
            text="⏹ Stop",
            command=self.stop_processing,
            state="disabled",
        )
        self.stop_btn.grid(row=0, column=1, padx=5)

        self.copy_logs_btn = ttk.Button(
            btn_frame, text="📋 Copy Logs", command=self.copy_logs
        )
        self.copy_logs_btn.grid(row=0, column=2, padx=5)

        self.export_logs_btn = ttk.Button(
            btn_frame, text="💾 Export Logs", command=self.export_logs
        )
        self.export_logs_btn.grid(row=0, column=3, padx=5)

        self.clear_logs_btn = ttk.Button(
            btn_frame, text="🗑 Clear Logs", command=self.clear_logs
        )
        self.clear_logs_btn.grid(row=0, column=4, padx=5)

        self.export_template_btn = ttk.Button(
            btn_frame,
            text="📄 Export Template",
            command=lambda: export_template(
                self.template_columns,
                self.template_data,
                self.template_filename,
            ),
        )
        self.export_template_btn.grid(row=0, column=5, padx=5)

        self.controls = [
            self.add_btn,
            self.remove_btn,
            self.clear_btn,
            self.browse_btn,
            self.generate_btn,
            self.stop_btn,
            self.copy_logs_btn,
            self.export_logs_btn,
            self.clear_logs_btn,
            self.export_template_btn,
        ]

        tab.grid_columnconfigure(1, weight=1)
        tab.grid_rowconfigure(0, weight=1)
        tab.grid_rowconfigure(4, weight=1)

    # ===== File List Management =====
    def update_file_count(self):
        self.count_label.config(text=f"Files Imported: {len(self.files)}")

    def import_files(self, paths):
        if not paths:
            return
        new_items = []
        for path in paths:
            path = os.path.normpath(path)
            if path in self.files or not os.path.isfile(path):
                continue
            if not path.lower().endswith((".xlsx", ".xls", ".csv")):
                continue

            self.files.append(path)
            filename = os.path.basename(path)
            item = self.tree.insert("", "end", values=(filename, path))
            new_items.append(item)

        if new_items:
            self.tree.selection_set(new_items)
            self.tree.focus(new_items[-1])
            self.tree.see(new_items[-1])

        self.update_file_count()

    def add_files(self):
        paths = filedialog.askopenfilenames(
            filetypes=[
                ("Excel & CSV Files", "*.xlsx *.xls *.csv"),
                ("Excel Files", "*.xlsx *.xls"),
                ("CSV Files", "*.csv"),
            ]
        )
        if paths:
            self.import_files(paths)

    def remove_selected_files(self):
        selected = self.tree.selection()
        if not selected:
            return
        for item in selected:
            values = self.tree.item(item, "values")
            full_path = values[1]
            if full_path in self.files:
                self.files.remove(full_path)
            self.tree.delete(item)
        self.update_file_count()

    def clear_files(self):
        self.tree.delete(*self.tree.get_children())
        self.files.clear()
        self.update_file_count()

    def highlight_processing_file(self, input_path):
        for item in self.tree.get_children():
            values = self.tree.item(item, "values")
            if values[1] == input_path:
                self.tree.selection_set(item)
                self.tree.focus(item)
                self.tree.see(item)
                break

    def remove_processed_paths(self, processed_paths):
        for path in processed_paths:
            if path in self.files:
                self.files.remove(path)
            for item in self.tree.get_children():
                values = self.tree.item(item, "values")
                if values[1] == path:
                    self.tree.delete(item)
                    break
        self.update_file_count()

    # ===== Log & Search Helpers =====
    def focus_search(self):
        self.search_entry.focus_set()
        self.search_entry.select_range(0, "end")
        self.search_entry.icursor("end")

    def log(self, message):
        self.txt_log.insert(END, message + "\n")
        self.txt_log.see(END)

    def clear_logs(self):
        self.txt_log.delete(1.0, END)
        self.highlight_log_matches()

    def copy_logs(self):
        logs = self.txt_log.get("1.0", END).strip()
        if logs:
            self.txt_log.clipboard_clear()
            self.txt_log.clipboard_append(logs)
            self.txt_log.update()
            messagebox.showinfo("Copied", "Logs copied to clipboard.")

    def export_logs(self):
        logs = self.txt_log.get("1.0", END).strip()
        if not logs:
            messagebox.showinfo("No Logs", "There are no logs to export.")
            return
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[("Text Files", "*.txt")]
        )
        if file_path:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(logs)
                messagebox.showinfo("Success", f"Logs saved to:\n{file_path}")
            except Exception as e:
                messagebox.showerror("Error saving logs", str(e))

    def show_current_match(self):
        if not self.search_state["matches"]:
            self.match_label.config(text="0 / 0")
            return
        self.txt_log.tag_remove("current_match", "1.0", "end")
        start, end = self.search_state["matches"][self.search_state["current"]]
        self.txt_log.tag_add("current_match", start, end)
        self.txt_log.see(start)
        self.match_label.config(
            text=f"{self.search_state['current'] + 1} / {len(self.search_state['matches'])}"
        )

    def highlight_log_matches(self):
        self.txt_log.tag_remove("search_match", "1.0", "end")
        self.txt_log.tag_remove("current_match", "1.0", "end")
        self.search_state["matches"].clear()
        self.search_state["current"] = -1

        search_text = self.search_var.get()
        if not search_text:
            self.match_label.config(text="0 / 0")
            return

        start = "1.0"
        while True:
            pos = self.txt_log.search(
                search_text, start, stopindex="end", nocase=True
            )
            if not pos:
                break
            end = f"{pos}+{len(search_text)}c"
            self.txt_log.tag_add("search_match", pos, end)
            self.search_state["matches"].append((pos, end))
            start = end

        if self.search_state["matches"]:
            self.search_state["current"] = 0
            self.show_current_match()
        else:
            self.match_label.config(text="0 / 0")

    def goto_next_match(self):
        if not self.search_state["matches"]:
            return
        self.search_state["current"] = (
            self.search_state["current"] + 1
        ) % len(self.search_state["matches"])
        self.show_current_match()

    def goto_previous_match(self):
        if not self.search_state["matches"]:
            return
        self.search_state["current"] = (
            self.search_state["current"] - 1
        ) % len(self.search_state["matches"])
        self.show_current_match()

    # ===== Output Folder & Parallel Execution =====
    def browse_output(self):
        path = filedialog.askdirectory()
        if path:
            self.entry_output.delete(0, END)
            self.entry_output.insert(0, path)

    def set_controls_state(self, state):
        for widget in self.controls:
            try:
                widget.config(state=state)
            except Exception:
                pass

    def stop_processing(self):
        self.stop_event.set()
        self.status_label.config(text="Stopping...")

    def start_generation(self):
        if not self.files:
            messagebox.showerror(
                "Error", "Please add at least one Excel or CSV file."
            )
            return

        output_folder = self.entry_output.get().strip()
        if not output_folder or not os.path.isdir(output_folder):
            messagebox.showerror("Error", "Please select a valid output folder.")
            return

        self.stop_event.clear()
        self.is_running = True
        files_snapshot = list(self.files)
        total_files = len(files_snapshot)

        self.progress.configure(maximum=total_files, value=0)
        self.status_label.config(text="Starting...")
        self.set_controls_state("disabled")
        self.stop_btn.config(state="normal")

        threading.Thread(
            target=self._run_worker,
            args=(files_snapshot, output_folder),
            daemon=True,
        ).start()

    def _run_worker(self, files_snapshot, output_folder):
        def on_file_started(input_path):
            self.gui(self.highlight_processing_file, input_path)

        def on_file_finished(input_path, logs, processed_count, total_count):
            in_fname = os.path.basename(input_path)

            def update_ui():
                for msg in logs:
                    self.log(msg)
                self.status_label.config(
                    text=f"Processing: {in_fname} {processed_count}/{total_count}"
                )
                self.progress.configure(value=processed_count)

            self.gui(update_ui)

        try:
            processed_files, failed_files, processed_paths = run_parallel_batch(
                file_paths=files_snapshot,
                output_folder=output_folder,
                processor_fn=self.processor_fn,
                stop_event=self.stop_event,
                on_file_started=on_file_started,
                on_file_finished=on_file_finished,
            )
        except Exception as exc:
            def handle_crash():
                self.is_running = False
                self.set_controls_state("normal")
                self.stop_btn.config(state="disabled")
                self.status_label.config(text="Failed")
                messagebox.showerror("Processing Error", str(exc))

            self.gui(handle_crash)
            return

        def finalize_ui():
            self.is_running = False
            self.set_controls_state("normal")
            self.stop_btn.config(state="disabled")

            if self.stop_event.is_set():
                self.remove_processed_paths(processed_paths)
                self.status_label.config(text="Stopped")
                messagebox.showinfo(
                    "Processing Stopped",
                    f"✔ Successful: {processed_files}\n"
                    f"✖ Failed: {failed_files}\n"
                    f"⏭ Remaining: {len(self.files)}\n\n"
                    f"Processed files have been removed from the list.",
                )
                open_folder(output_folder)
                return

            if processed_files > 0:
                self.status_label.config(text="Completed")
                messagebox.showinfo(
                    "Completed",
                    f"✔ Successful: {processed_files}\n"
                    f"✖ Failed: {failed_files}\n\n"
                    f"Output Folder:\n{output_folder}",
                )
                if failed_files == 0:
                    self.clear_files()
                open_folder(output_folder)
            else:
                self.status_label.config(text="Failed")
                messagebox.showwarning(
                    "Completed",
                    "No files were processed successfully.\n\n"
                    "Please check the log window for details.",
                )

        self.gui(finalize_ui)