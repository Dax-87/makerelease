import shlex
import shutil
import subprocess
import sys
from pathlib import Path


def build_command(command, workdir=None) -> str:
    """Rende una lista di argomenti una stringa shell sicura."""
    prefix = f"cd {shlex.quote(str(workdir))} && " if workdir else ""
    return prefix + shlex.join([str(part) for part in command])


def open_in_terminal(command: str, workdir=None) -> None:
    """Apre il comando in un terminale per permettere l'interazione."""
    if sys.platform == "darwin":
        script = (
            "on run argv\n"
            'tell application "Terminal"\n'
            "activate\n"
            "do script (item 1 of argv)\n"
            "end tell\n"
            "end run"
        )
        result = subprocess.run(
            ["osascript", "-e", script, command], capture_output=True, text=True, check=False
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "Impossibile aprire il Terminale")
    elif sys.platform.startswith("win"):
        subprocess.Popen(command, cwd=str(workdir) if workdir else None, shell=True)
    else:
        terminals = [
            ["x-terminal-emulator", "-e", "sh", "-c", command],
            ["gnome-terminal", "--", "sh", "-c", command],
            ["konsole", "-e", "sh", "-c", command],
            ["xterm", "-e", "sh", "-c", command],
        ]
        for terminal in terminals:
            if shutil.which(terminal[0]):
                subprocess.Popen(terminal, cwd=str(workdir) if workdir else None)
                return
        raise RuntimeError("Nessun terminale disponibile. Esegui manualmente:\n" + command)


def stream_command(command, workdir, on_line):
    """Esegue il comando e passa ogni riga di output alla callback."""
    process = subprocess.Popen(
        [str(part) for part in command],
        cwd=str(workdir) if workdir else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    if process.stdout:
        for line in process.stdout:
            on_line(line.rstrip("\n"))
    return process.wait()


def default_python() -> str:
    return sys.executable or "python3"


def package_root() -> Path:
    return Path(__file__).resolve().parents[2]


def command_for(module: str, *args) -> list:
    """Costruisce il comando per eseguire un modulo del pacchetto.

    Preferisce lo script console installato (es. ``makerelease-batch``),
    poi il wrapper nella root del repository, infine ``python -m``.
    """
    console_scripts = {
        "makerelease.cli": ("makerelease", "makerelease.py"),
        "makerelease.batch": ("makerelease-batch", "batch_makerelease.py"),
    }
    console_name, wrapper_name = console_scripts[module]

    console = Path(sys.executable).parent / console_name
    if console.exists():
        return [str(console), *[str(arg) for arg in args]]

    wrapper = package_root() / wrapper_name
    if wrapper.exists():
        return [default_python(), str(wrapper), *[str(arg) for arg in args]]

    return [default_python(), "-m", module, *[str(arg) for arg in args]]

