import os
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import ttkbootstrap as tb
from ttkbootstrap.constants import *
import concurrent.futures
import time
import uuid
import webbrowser


class PythonRunnerApp(tb.Window):
    def __init__(self):
        super().__init__(themename="cyborg")
        self.title("🐍 Python Script Runner")
        self.geometry("1000x600")

        self.directory = ""
        self.scripts = {}  # {script_path: {"enabled": tk.BooleanVar(), "widget": checkbox}}
        self.create_widgets()

    def create_widgets(self):
        # Top bar (directory selector)
        dir_frame = tb.Frame(self, padding=10)
        dir_frame.pack(fill=X)

        self.dir_label = tb.Label(dir_frame, text="No directory selected", anchor="w")
        self.dir_label.pack(side=LEFT, expand=True, fill=X)

        browse_btn = tb.Button(
            dir_frame, text="📂 Browse Folder", bootstyle="primary", command=self.browse_folder
        )
        browse_btn.pack(side=RIGHT, padx=(10, 0))

        # Main content area
        main_frame = tb.Frame(self, padding=10)
        main_frame.pack(fill=BOTH, expand=True)

        # Left panel: Scripts Found
        left_frame = tb.LabelFrame(main_frame, text="Scripts Found", padding=10, bootstyle="info")
        left_frame.pack(side=LEFT, fill=BOTH, expand=True, padx=(0, 10))

        # Dropdown menu
        self.dropdown_var = tk.StringVar(value="Toggle script...")
        self.dropdown = tb.Combobox(left_frame, textvariable=self.dropdown_var, state="readonly")
        self.dropdown.pack(fill=X, pady=(0, 5))
        self.dropdown.bind("<<ComboboxSelected>>", self.toggle_script_from_dropdown)

        # Frame for checkboxes + open buttons
        self.check_frame = tb.Frame(left_frame)
        self.check_frame.pack(fill=BOTH, expand=True)

        # Select All button
        select_all_btn = tb.Button(left_frame, text="✅ Select All Scripts", bootstyle="secondary", command=self.select_all_scripts)
        select_all_btn.pack(pady=5, fill=X)

        # Right panel: Execution Status
        right_frame = tb.LabelFrame(main_frame, text="Execution Status", padding=10, bootstyle="secondary")
        right_frame.pack(side=RIGHT, fill=BOTH, expand=True)

        self.tree = tb.Treeview(
            right_frame,
            columns=("Unique ID", "Status", "Time", "Results"),
            show='headings',
            height=18,
            bootstyle="success"
        )
        self.tree.heading("Unique ID", text="Unique ID")
        self.tree.heading("Status", text="Status")
        self.tree.heading("Time", text="Time (s)")
        self.tree.heading("Results", text="Results")
        self.tree.column("Unique ID", anchor="center", width=150)
        self.tree.column("Status", anchor="center", width=100)
        self.tree.column("Time", anchor="center", width=80)
        self.tree.column("Results", anchor="w", width=300)
        self.tree.pack(fill=BOTH, expand=True)

        # Bottom: Run button
        run_frame = tb.Frame(self, padding=10)
        run_frame.pack(fill=X)

        run_btn = tb.Button(
            run_frame, text="▶ Run Selected Scripts", bootstyle="success", command=self.run_selected_scripts
        )
        run_btn.pack(pady=5)

    def browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.directory = folder
            self.dir_label.config(text=folder)
            self.load_scripts()

    def load_scripts(self):
        self.scripts.clear()
        for widget in self.check_frame.winfo_children():
            widget.destroy()
        self.tree.delete(*self.tree.get_children())

        found = []
        for root, _, files in os.walk(self.directory):
            for file in files:
                if file.endswith(".py"):
                    found.append(os.path.join(root, file))

        for script in found:
            var = tk.BooleanVar(value=False)

            # Row frame with checkbox + open button
            row_frame = tb.Frame(self.check_frame)
            row_frame.pack(fill=X, pady=2)

            cb = tb.Checkbutton(
                row_frame, text=os.path.basename(script), variable=var,
                bootstyle="round-toggle",
                command=lambda s=script: self.update_checkbox_style(s)
            )
            cb.pack(side=LEFT, anchor="w")

            open_btn = tb.Button(
                row_frame, text="Open", bootstyle="secondary-outline",
                width=6, command=lambda s=script: self.open_script(s)
            )
            open_btn.pack(side=RIGHT, padx=(5, 0))

            self.scripts[script] = {"enabled": var, "widget": cb}
            self.tree.insert("", tk.END, iid=script, values=("—", "⏸ Not Run", "—", ""))

        # Update dropdown
        self.dropdown["values"] = [os.path.basename(s) for s in self.scripts]

    def update_checkbox_style(self, script):
        """Fade out disabled scripts by changing text color."""
        cb = self.scripts[script]["widget"]
        if self.scripts[script]["enabled"].get():
            cb.configure(foreground="black")
        else:
            cb.configure(foreground="gray")

    def toggle_script_from_dropdown(self, event):
        script_name = self.dropdown_var.get()
        for path, meta in self.scripts.items():
            if os.path.basename(path) == script_name:
                current = meta["enabled"].get()
                meta["enabled"].set(not current)
                self.update_checkbox_style(path)
                break
        self.dropdown_var.set("Toggle script...")

    def select_all_scripts(self):
        for path, meta in self.scripts.items():
            meta["enabled"].set(True)
            self.update_checkbox_style(path)

    def run_selected_scripts(self):
        selected = [s for s, m in self.scripts.items() if m["enabled"].get()]
        if not selected:
            messagebox.showwarning("No Selection", "Please select one or more scripts to run.")
            return
        threading.Thread(target=self.run_parallel, args=(selected,), daemon=True).start()

    def run_parallel(self, scripts):
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            futures = {executor.submit(self.run_single_script, script): script for script in scripts}
            for future in concurrent.futures.as_completed(futures):
                pass  # GUI updates inside run_single_script

    def run_single_script(self, script):
        unique_id = str(uuid.uuid4())[:8]
        self.update_status(script, unique_id, "⏳ Running…", "—", "")

        start = time.perf_counter()
        try:
            result = subprocess.run(
                ["python", script], capture_output=True, text=True, timeout=60
            )
            elapsed = round(time.perf_counter() - start, 2)
            if result.returncode == 0:
                self.update_status(script, unique_id, "✅ Pass", str(elapsed), result.stdout.strip()[:80])
            else:
                self.update_status(script, unique_id, "❌ Fail", str(elapsed), result.stderr.strip()[:80])
        except Exception as e:
            elapsed = round(time.perf_counter() - start, 2)
            self.update_status(script, unique_id, "⚠️ Error", str(elapsed), str(e))

    def update_status(self, script, uid, status, elapsed, results):
        def update():
            if self.tree.exists(script):
                self.tree.set(script, "Unique ID", uid)
                self.tree.set(script, "Status", status)
                self.tree.set(script, "Time", elapsed)
                self.tree.set(script, "Results", results)
        self.after(0, update)

    def open_script(self, script):
        webbrowser.open(script)  # open in default system editor


if __name__ == "__main__":
    app = PythonRunnerApp()
    app.mainloop()
