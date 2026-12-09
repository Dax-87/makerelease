import os
from pathlib import Path


def _config_candidates():
    configured = os.environ.get("MAKERELEASE_CONFIG")
    if configured:
        yield Path(configured).expanduser()
    yield Path.cwd() / "config"
    yield Path(__file__).resolve().parents[2] / "config"
    yield Path.home() / ".config" / "makerelease"


def find_config_dir() -> Path:
    """Trova la cartella di configurazione.

    Ordine: variabile ``MAKERELEASE_CONFIG``, ``./config``, la cartella
    ``config`` del repository (uso da sorgente), ``~/.config/makerelease``.
    """
    candidates = list(_config_candidates())
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return Path.cwd() / "config"


def get_working_dir() -> Path:
    """Directory di lavoro: il repo se ha ``config/``, altrimenti la cwd."""
    repo_root = Path(__file__).resolve().parents[2]
    if (repo_root / "config").is_dir():
        return repo_root
    return Path.cwd()


root = str(Path(__file__).resolve().parents[2])
config = str(find_config_dir())

keys = os.path.join(config, "keys.json")
screenshots = os.path.join(config, "screenshots.txt")
trackers = os.path.join(config, "trackers.txt")

# Trova tutti i file che iniziano con "template" nella cartella config
templates = (
    sorted(file for file in os.listdir(config) if file.startswith("template") and file.endswith(".jinja"))
    if os.path.isdir(config)
    else []
)
