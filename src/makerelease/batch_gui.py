import re
import sys
import threading
from tkinter import BooleanVar, StringVar, filedialog, messagebox

import customtkinter as ctk

from . import constants
from .batch import get_folders_from_directory, get_paths_from_directory
from .terminal import build_command, command_for, open_in_terminal, stream_command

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


class BatchApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MakeRelease - Batch Processing")
        self.geometry("600x760")
        self.grid_columnconfigure(0, weight=1)
        self.running = False

        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        ctk.CTkLabel(
            self, text="Batch Processing Mode", fg_color="transparent", font=("Arial", 16, "bold")
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(10, 0))

        ctk.CTkLabel(self, text="Cosa vuoi processare", fg_color="transparent").grid(
            row=1, column=0, sticky="w", padx=10, pady=(15, 0)
        )
        self.mode_var = StringVar(value=MODE_FILES)
        self.mode_menu = ctk.CTkOptionMenu(
            self, values=[MODE_FILES, MODE_FOLDERS], variable=self.mode_var, command=self.on_mode_change
        )
        self.mode_menu.grid(row=2, column=0, sticky="nsew", padx=10, pady=2)

        ctk.CTkLabel(self, text="Select directory to process", fg_color="transparent").grid(
            row=3, column=0, sticky="w", padx=10, pady=(15, 0)
        )
        self.select_button = ctk.CTkButton(self, text="Select Directory", command=self.select)
        self.select_button.grid(row=4, column=0, sticky="nsew", padx=10, pady=2)

        self.selected_path = StringVar(value="")
        self.selected_path_label = ctk.CTkLabel(
            self, text="No directory selected", fg_color="transparent", wraplength=560, justify="left"
        )
        self.selected_path_label.grid(row=5, column=0, sticky="w", padx=10, pady=2)

        ctk.CTkLabel(self, text="Tipo di release", fg_color="transparent").grid(
            row=6, column=0, sticky="w", padx=10, pady=(10, 0)
        )
        self.type_var = StringVar(value=TYPE_AUTO)
        self.type_menu = ctk.CTkOptionMenu(self, values=list(FILE_TYPES.keys()), variable=self.type_var)
        self.type_menu.grid(row=7, column=0, sticky="nsew", padx=10, pady=2)

        self.var_rename = BooleanVar(value=False)
        self.rename_switch = ctk.CTkSwitch(self, text="Rename the file", variable=self.var_rename)
        self.rename_switch.grid(row=8, column=0, sticky="nsew", padx=10, pady=2)

        self.var_force = BooleanVar(value=False)
        self.force_switch = ctk.CTkSwitch(
            self, text="Forza rigenerazione (_files esistente)", variable=self.var_force
        )
        self.force_switch.grid(row=9, column=0, sticky="nsew", padx=10, pady=2)

        self.var_auto = BooleanVar(value=False)
        self.auto_switch = ctk.CTkSwitch(
            self,
            text="Automatico (primo risultato TMDB, senza prompt)",
            variable=self.var_auto,
        )
        self.auto_switch.grid(row=10, column=0, sticky="nsew", padx=10, pady=2)

        ctk.CTkLabel(self, text="Add custom crew name (optional)", fg_color="transparent").grid(
            row=11, column=0, sticky="w", padx=10, pady=0
        )
        self.var_crew = StringVar(value="")
        self.crew_entry = ctk.CTkEntry(self, textvariable=self.var_crew)
        self.crew_entry.grid(row=12, column=0, sticky="nsew", padx=10, pady=2)

        ctk.CTkLabel(self, text="Add TMDB ID (optional, solo un elemento)", fg_color="transparent").grid(
            row=13, column=0, sticky="w", padx=10, pady=0
        )
        self.var_idtmdb = StringVar(value="")
        self.idtmdb_entry = ctk.CTkEntry(self, textvariable=self.var_idtmdb)
        self.idtmdb_entry.grid(row=14, column=0, sticky="nsew", padx=10, pady=2)

        self.process_button = ctk.CTkButton(
            self, text="Start Batch Processing!", state="disabled", command=self.start_batch
        )
        self.process_button.grid(row=15, column=0, sticky="nsew", padx=10, pady=(12, 2))

        self.progress = ctk.CTkProgressBar(self)
        self.progress.grid(row=16, column=0, sticky="nsew", padx=10, pady=(5, 2))
        self.progress.set(0)

        self.log = ctk.CTkTextbox(self, height=150, state="disabled")
        self.log.grid(row=17, column=0, sticky="nsew", padx=10, pady=(2, 5))

        self.author_label = ctk.CTkLabel(
            self,
            justify="left",
            text="Authors: RickSanchez & Norman (modified by Zatopeki)",
            fg_color="transparent",
        )
        self.author_label.grid(row=18, column=0, sticky="w", padx=10, pady=(5, 0))

        self.check_updates = ctk.CTkLabel(
            self,
            justify="left",
            text="Check for updates",
            fg_color="transparent",
            text_color="green",
            cursor="hand2",
        )
        self.check_updates.bind("<Button-1>", lambda e: self.open_url("https://github.com/Dax-87/makerelease"))
        self.check_updates.grid(row=19, column=0, sticky="w", padx=10, pady=(0, 10))

    @staticmethod
    def open_url(url: str) -> None:
        import webbrowser

        webbrowser.open_new(url)

    def on_mode_change(self, mode):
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

    def count_items(self):
        directory = self.selected_path.get()
        if self.mode_var.get() == MODE_FOLDERS:
            return len(get_folders_from_directory(directory))
        return len(get_paths_from_directory(directory))

    def build_command(self):
        types = FOLDER_TYPES if self.mode_var.get() == MODE_FOLDERS else FILE_TYPES
        release_type = types.get(self.type_var.get())

        command = command_for(
            "makerelease.batch",
            "-d",
            self.selected_path.get(),
        )

        if self.mode_var.get() == MODE_FOLDERS:
            command.append("--folders-only")
        if release_type:
            command.extend(["-t", release_type])
        if self.var_rename.get():
            command.append("-r")
        if self.var_force.get():
            command.append("--force")
        if self.var_crew.get().strip():
            command.extend(["-c", self.var_crew.get().strip()])
        if self.var_idtmdb.get().strip():
            command.extend(["-i", self.var_idtmdb.get().strip()])
        if self.var_auto.get():
            command.extend(["--auto", "--yes"])

        return command

    def start_batch(self):
        if not self.selected_path.get():
            messagebox.showerror("Errore", "Seleziona prima una directory!")
            return

        if self.var_idtmdb.get().strip():
            try:
                count = self.count_items()
            except OSError as error:
                messagebox.showerror("Errore", str(error))
                return

            if count != 1:
                messagebox.showerror(
                    "ID TMDB",
                    "L'ID TMDB può essere usato solo quando c'è un solo elemento "
                    f"(trovati {count}).",
                )
                return

        if self.running:
            return

        working_dir = constants.get_working_dir()
        command = self.build_command()

        if not self.var_auto.get():
            open_in_terminal(build_command(command, working_dir), working_dir)
            self.append_log("Batch avviato nel Terminale.")
            return

        self.running = True
        self.process_button.configure(state="disabled")
        self.progress.configure(mode="determinate")
        self.progress.set(0)
        self.append_log("Avvio batch in modalità automatica...")

        thread = threading.Thread(target=self.run_command, args=(command, working_dir))
        thread.daemon = True
        thread.start()

    def run_command(self, command, working_dir):
        try:
            code = stream_command(command, working_dir, self.report_line)
        except Exception as error:  # noqa: BLE001
            self.after(0, self.finish, 1, str(error))
            return

        self.after(0, self.finish, code, None)

    def report_line(self, line: str) -> None:
        self.after(0, self.append_log, line)
        match = re.search(r"PROCESSAMENTO (\d+)/(\d+)", line)
        if match:
            current, total = int(match.group(1)), int(match.group(2))
            self.after(0, self.set_progress, current / total if total else 0)

    def set_progress(self, value: float) -> None:
        self.progress.set(value)

    def append_log(self, line: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def finish(self, code: int, error) -> None:
        self.running = False
        self.process_button.configure(state="normal")

        if error:
            self.append_log(f"Errore: {error}")
        elif code == 0:
            self.progress.set(1)
            self.append_log("Batch completato.")
        else:
            self.append_log(f"Batch terminato con codice {code}.")


def main():
    app = BatchApp()
    app.mainloop()


if __name__ == "__main__":
    sys.exit(main())
