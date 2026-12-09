import sys
from pathlib import Path

# Assicura che i test usino il pacchetto in src/ e non gli script wrapper
# presenti nella root del repository (che hanno lo stesso nome del pacchetto).
SRC = str(Path(__file__).resolve().parents[1] / "src")
while SRC in sys.path:
    sys.path.remove(SRC)
sys.path.insert(0, SRC)
