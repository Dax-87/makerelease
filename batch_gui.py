import shlex
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from tkinter import BooleanVar, StringVar, filedialog, messagebox

import customtkinter as ctk

BASE_DIR = Path(__file__).resolve().parent
BATCH_SCRIPT = BASE_DIR / "batch_makerelease.py"
VENV_PYTHON = BASE_DIR / "venv" / "bin" / "python"

MODE_FILES = "File nella cartella"
MODE_FOLDERS = "Cartelle (release)"

TYPE_AUTO = "Automatico"
FILE_TYPES = {
    TYPE_AUTO: None,
    "Film (file singolo)": "movie",
}
FOLDER_TYPES = {
    TYPE_AUTO: None,
    "Film (cartella)": "movie_folder",
    "Serie TV (episodio)": "tv_single",
    "Serie TV (multi-stagione)": "tv_multi",
}


def callback(url):
    webbrowser.open_new(url)


class BatchApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MakeRelease - Batch Processing")
        self.geometry("460x620")
        self.grid_columnconfigure(0, weight=1)

        # Modes: system (default), light, dark
        ctk.set_appearance_mode("System")
        # Themes: blue (default), dark-blue, green
        ctk.set_default_color_theme("blue")

        ctk.CTkLabel(self, text="Batch Processing Mode", fg_color="transparent", font=("Arial", 16, "bold")).grid(
            row=0, column=0, sticky="w", padx=10, pady=(10, 0)
        )

        ctk.CTkLabel(self, text="Cosa vuoi processare", fg_color="transparent").grid(
            row=1, column=0, sticky="w", padx=10, pady=(20, 0)
        )
        self.mode_var = StringVar(value=MODE_FILES)
        self.mode_menu = ctk.CTkOptionMenu(
            self, values=[MODE_FILES, MODE_FOLDERS], variable=self.mode_var, command=self.on_mode_change
        )
        self.mode_menu.grid(row=2, column=0, sticky="nsew", padx=10, pady=2)

        ctk.CTkLabel(self, text="Select directory to process", fg_color="transparent").grid(
            row=3, column=0, sticky="w", padx=10, pady=(20, 0)
        )

        self.select_button = ctk.CTkButton(self, text="Select Directory", command=self.select)
        self.select_button.grid(row=4, column=0, sticky="nsew", padx=10, pady=5)

        self.selected_path = StringVar(value="")
        self.selected_path_label = ctk.CTkLabel(
            self, text="No directory selected", fg_color="transparent", wraplength=420, justify="left"
        )
        self.selected_path_label.grid(row=5, column=0, sticky="w", padx=10, pady=5)

        ctk.CTkLabel(self, text="Tipo di release", fg_color="transparent").grid(
            row=6, column=0, sticky="w", padx=10, pady=(10, 0)
        )
        self.type_var = StringVar(value=TYPE_AUTO)
        self.type_menu = ctk.CTkOptionMenu(self, values=list(FILE_TYPES.keys()), variable=self.type_var)
        self.type_menu.grid(row=7, column=0, sticky="nsew", padx=10, pady=2)

        self.process_button = ctk.CTkButton(
            self, text="Start Batch Processing!", state="disabled", command=self.start_batch
        )
        self.process_button.grid(row=8, column=0, sticky="nsew", padx=10, pady=(15, 5))

        self.var_rename = BooleanVar(value=False)
        self.rename_switch = ctk.CTkSwitch(self, text="Rename the file", variable=self.var_rename)
        self.rename_switch.grid(row=9, column=0, sticky="nsew", padx=10, pady=5)

        # Add custom crew name
        ctk.CTkLabel(self, text="Add custom crew name (optional)", fg_color="transparent").grid(
            row=10, column=0, sticky="w", padx=10, pady=0
        )
        self.var_crew = StringVar(value="")
        self.crew_entry = ctk.CTkEntry(self, textvariable=self.var_crew)
        self.crew_entry.grid(row=11, column=0, sticky="nsew", padx=10, pady=2)

        # Add TMDB ID
        ctk.CTkLabel(self, text="Add TMDB ID (optional)", fg_color="transparent").grid(
            row=12, column=0, sticky="w", padx=10, pady=0
        )
        self.var_idtmdb = StringVar(value="")
        self.idtmdb_entry = ctk.CTkEntry(self, textvariable=self.var_idtmdb)
        self.idtmdb_entry.grid(row=13, column=0, sticky="nsew", padx=10, pady=2)

        self.author_label = ctk.CTkLabel(
            self,
            justify="left",
            text="Authors: RickSanchez & Norman (modified by Zatopeki)",
            fg_color="transparent",
        )
        self.author_label.grid(row=14, column=0, sticky="w", padx=10, pady=(10, 0))

        self.check_updates = ctk.CTkLabel(
            self,
            justify="left",
            text="Check for updates",
            fg_color="transparent",
            text_color="green",
        )
        self.check_updates.bind(
            "<Button-1>",
            lambda e: callback("https://github.com/c137ricksanchez/automatic-releaser"),
        )
        self.check_updates.grid(row=15, column=0, sticky="w", padx=10, pady=0)

        self.progress_label = ctk.CTkLabel(self, text="", fg_color="transparent", wraplength=420, justify="left")
        self.progress_label.grid(row=16, column=0, sticky="w", padx=10, pady=5)

    def on_mode_change(self, mode):
        """Mostra solo i tipi compatibili con la modalità scelta."""
        types = FOLDER_TYPES if mode == MODE_FOLDERS else FILE_TYPES
        self.type_menu.configure(values=list(types.keys()))
        if self.type_var.get() not in types:
            self.type_var.set(TYPE_AUTO)

    def select(self):
        directory_path = filedialog.askdirectory()
        if directory_path:
            self.selected_path.set(directory_path)
            self.process_button.configure(state="normal")
            self.select_button.configure(text="Change Directory")
            self.selected_path_label.configure(text=f"Selected: {directory_path}")

    def build_command(self):
        """Costruisce il comando per batch_makerelease.py."""
        python = str(VENV_PYTHON) if VENV_PYTHON.exists() else (sys.executable or "python3")

        types = FOLDER_TYPES if self.mode_var.get() == MODE_FOLDERS else FILE_TYPES
        release_type = types.get(self.type_var.get())

        cmd = [python, str(BATCH_SCRIPT), "-d", self.selected_path.get()]

        if self.mode_var.get() == MODE_FOLDERS:
            cmd.append("--folders-only")

        if release_type:
            cmd.extend(["-t", release_type])

        if self.var_rename.get():
            cmd.append("-r")

        if self.var_crew.get().strip():
            cmd.extend(["-c", self.var_crew.get().strip()])

        if self.var_idtmdb.get().strip():
            cmd.extend(["-i", self.var_idtmdb.get().strip()])

        return cmd

    def start_batch(self):
        if not self.selected_path.get():
            messagebox.showerror("Errore", "Seleziona prima una directory!")
            return

        if self.var_idtmdb.get().strip():
            proceed = messagebox.askyesno(
                "ID TMDB",
                "L'ID TMDB verrà applicato a TUTTI gli elementi trovati.\nVuoi continuare?",
            )
            if not proceed:
                return

        self.process_button.configure(state="disabled")
        self.progress_label.configure(text="Avvio del batch in corso...")

        # Avvia il processo batch in background
        thread = threading.Thread(target=self.run_batch)
        thread.daemon = True
        thread.start()

    def open_in_terminal(self, command):
        """Apre il comando in un terminale per permettere l'interazione."""
        if sys.platform == "darwin":
            script = (
                'on run argv\n'
                'tell application "Terminal"\n'
                "activate\n"
                "do script (item 1 of argv)\n"
                "end tell\n"
                "end run"
            )
            result = subprocess.run(["osascript", "-e", script, command], capture_output=True, text=True, check=False)
            if result.returncode != 0:
                raise RuntimeError(result.stderr.strip() or "Impossibile aprire il Terminale")
        elif sys.platform.startswith("win"):
            subprocess.Popen(command, cwd=str(BASE_DIR), creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            terminals = [
                ["x-terminal-emulator", "-e", "sh", "-c", command],
                ["gnome-terminal", "--", "sh", "-c", command],
                ["konsole", "-e", "sh", "-c", command],
                ["xterm", "-e", "sh", "-c", command],
            ]
            for terminal in terminals:
                if shutil.which(terminal[0]):
                    subprocess.Popen(terminal, cwd=str(BASE_DIR))
                    break
            else:
                raise RuntimeError("Nessun terminale disponibile. Esegui manualmente:\n" + command)

    def run_batch(self):
        try:
            cmd = self.build_command()
            terminal_cmd = f"cd {shlex.quote(str(BASE_DIR))} && {shlex.join(cmd)}"
            self.open_in_terminal(terminal_cmd)
            self.after(0, lambda: self.progress_label.configure(text="Batch avviato nel terminale"))
        except Exception as error:  # noqa: BLE001 - ogni errore deve solo aggiornare la label
            self.after(0, self.batch_error, str(error))
        finally:
            self.after(0, lambda: self.process_button.configure(state="normal"))

    def batch_error(self, error_msg):
        self.progress_label.configure(text="Error occurred!")
        messagebox.showerror("Errore", f"Errore durante l'esecuzione:\n{error_msg}")


if __name__ == "__main__":
    app = BatchApp()
    app.mainloop()
