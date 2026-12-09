import os
import sys

# Permette di eseguire lo script dal repository senza installare il pacchetto
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from makerelease.batch import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
