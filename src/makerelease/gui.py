import sys
import threading
from tkinter import BooleanVar, StringVar, filedialog, messagebox

import customtkinter as ctk

from . import constants
from .terminal import build_command, command_for, open_in_terminal, stream_command

TYPES = {
    "Movie (File)": "movie",
    "Movie (Folder)": "movie_folder",
    "TV Series (Single Season)": "tv_single",
    "TV Series (Multiple Seasons)": "tv_multi",
}


class MyApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MakeRelease")
        self.geometry("560x640")
        self.grid_columnconfigure(0, weight=1)
        self.running = False

        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        ctk.CTkLabel(self, text="Select the type of release", fg_color="transparent").grid(
            row=0, column=0, sticky="w", padx=10, pady=(10, 0)
        )

        self.var_type = StringVar(value=list(TYPES.keys())[0])
        self.option_menu = ctk.CTkOptionMenu(self, variable=self.var_type, values=list(TYPES.keys()))
        self.option_menu.grid(row=1, column=0, sticky="nsew", padx=10, pady=2)

        self.select_button = ctk.CTkButton(self, text="Select Path", command=self.select)
        self.select_button.grid(row=2, column=0, sticky="nsew", padx=10, pady=2)

        self.selected_path = StringVar(value="")
        self.selected_path_label = ctk.CTkLabel(
            self, text="Path not selected", fg_color="transparent", wraplength=520, justify="left"
        )
        self.selected_path_label.grid(row=3, column=0, sticky="w", padx=10, pady=0)

        self.make_release_button = ctk.CTkButton(
            self, text="Make Release!", state="disabled", command=self.make_release
        )
        self.make_release_button.grid(row=4, column=0, sticky="nsew", padx=10, pady=(10, 2))

        self.var_rename = BooleanVar(value=False)
        self.rename_option_menu = ctk.CTkSwitch(self, text="Rename the file", variable=self.var_rename)
        self.rename_option_menu.grid(row=5, column=0, sticky="nsew", padx=10, pady=2)

        self.var_auto = BooleanVar(value=False)
        self.auto_switch = ctk.CTkSwitch(
            self,
            text="Automatico (primo risultato TMDB, senza prompt)",
            variable=self.var_auto,
        )
        self.auto_switch.grid(row=6, column=0, sticky="nsew", padx=10, pady=2)

        # Add custom crew name
        ctk.CTkLabel(self, text="Add custom crew name (optional)", fg_color="transparent").grid(
            row=7, column=0, sticky="w", padx=10, pady=0
        )
        self.var_crew = StringVar(value="")
        self.crew_entry = ctk.CTkEntry(self, textvariable=self.var_crew)
        self.crew_entry.grid(row=8, column=0, sticky="nsew", padx=10, pady=2)

        # Add TMDB ID
        ctk.CTkLabel(self, text="Add TMDB ID (optional)", fg_color="transparent").grid(
            row=9, column=0, sticky="w", padx=10, pady=0
        )
        self.var_idtmdb = StringVar(value="")
        self.idtmdb_entry = ctk.CTkEntry(self, textvariable=self.var_idtmdb)
        self.idtmdb_entry.grid(row=10, column=0, sticky="nsew", padx=10, pady=2)

        self.author_label = ctk.CTkLabel(
            self,
            justify="left",
            text="Authors: RickSanchez & Norman",
            fg_color="transparent",
        )
        self.author_label.grid(row=11, column=0, sticky="w", padx=10, pady=(10, 0))

        self.check_updates = ctk.CTkLabel(
            self,
            justify="left",
            text="Check for updates",
            fg_color="transparent",
            text_color="green",
            cursor="hand2",
        )
        self.check_updates.bind("<Button-1>", lambda e: self.open_url("https://github.com/Dax-87/makerelease"))
        self.check_updates.grid(row=12, column=0, sticky="w", padx=10, pady=0)

        self.progress = ctk.CTkProgressBar(self)
        self.progress.grid(row=13, column=0, sticky="nsew", padx=10, pady=(10, 2))
        self.progress.set(0)

        self.log = ctk.CTkTextbox(self, height=160, state="disabled")
        self.log.grid(row=14, column=0, sticky="nsew", padx=10, pady=(2, 10))

    @staticmethod
    def open_url(url: str) -> None:
        import webbrowser

        webbrowser.open_new(url)

    def select(self):
        if self.var_type.get() == "Movie (File)":
            file_path = filedialog.askopenfilename()
        else:
            file_path = filedialog.askdirectory()
        if file_path:
            self.selected_path.set(file_path)
            self.make_release_button.configure(state="normal")
            self.select_button.configure(text="Change Path")
            self.selected_path_label.configure(text=f"Selected path: {file_path}")

    def build_command(self):
        command = command_for(
            "makerelease.cli",
            self.selected_path.get(),
            "-t",
            TYPES[self.var_type.get()],
        )

        if self.var_rename.get():
            command.append("-r")
        if self.var_crew.get().strip():
            command.extend(["-c", self.var_crew.get().strip()])
        if self.var_idtmdb.get().strip():
            command.extend(["-i", self.var_idtmdb.get().strip()])
        if self.var_auto.get():
            command.append("--auto")

        return command

    def append_log(self, line: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def make_release(self):
        if not self.selected_path.get():
            messagebox.showerror("Errore", "Seleziona prima un path!")
            return

        if self.running:
            return

        working_dir = constants.get_working_dir()
        command = self.build_command()

        if not self.var_auto.get():
            # La modalità interattiva ha bisogno di un terminale per i prompt
            open_in_terminal(build_command(command, working_dir), working_dir)
            self.append_log("Release avviata nel Terminale.")
            return

        self.running = True
        self.make_release_button.configure(state="disabled")
        self.progress.configure(mode="indeterminate")
        self.progress.start()
        self.append_log("Avvio release in modalità automatica...")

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

    def finish(self, code: int, error) -> None:
        self.running = False
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set(1 if code == 0 else 0)
        self.make_release_button.configure(state="normal")

        if error:
            self.append_log(f"Errore: {error}")
        elif code == 0:
            self.append_log("Release completata.")
        else:
            self.append_log(f"Release terminata con codice {code}.")


def main():
    app = MyApp()
    app.mainloop()


if __name__ == "__main__":
    sys.exit(main())
