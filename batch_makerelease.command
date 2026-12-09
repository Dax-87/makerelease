#!/bin/bash

# Script per lanciare il batch processing di makerelease su macOS
# Doppio click per eseguire

# Ottieni la directory dello script
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"

# Vai nella directory del progetto
cd "$DIR"

# Attiva il virtual environment
source venv/bin/activate

# Avvia il GUI batch
python batch_gui.py