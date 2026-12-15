from tkinter import filedialog, messagebox
import pandas as pd


def export_template(columns, data, default_filename):
    file_path = filedialog.asksaveasfilename(
        defaultextension=".xlsx",
        filetypes=[("Excel Files", "*.xlsx")],
        initialfile=default_filename,
    )
    if file_path:
        try:
            df = pd.DataFrame(data, columns=columns)
            df.to_excel(file_path, index=False)
            messagebox.showinfo("Template Exported", f"Template saved as:\n{file_path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))