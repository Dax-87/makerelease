import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.makerelease import MakeRelease, ReleaseType

VIDEO_EXTENSIONS = (".mkv", ".mp4", ".avi", ".mov", ".wmv", ".m4v")
FILE_TYPES = (ReleaseType.MOVIE_FILE,)
FOLDER_TYPES = (ReleaseType.MOVIE_FOLDER, ReleaseType.TV_SINGLE, ReleaseType.TV_MULTI)


def is_hidden(path):
    """True per file/cartelle nascosti o per i metadati macOS (._*)."""
    return path.name.startswith(".")


def get_paths_from_directory(directory, extensions=None):
    """Trova tutti i file video nella directory indicata (non nelle sottocartelle)."""
    extensions = extensions or VIDEO_EXTENSIONS
    paths = [
        path
        for path in Path(directory).iterdir()
        if path.is_file() and not is_hidden(path) and path.suffix.lower() in extensions
    ]
    return sorted(str(path) for path in paths)


def contains_video(folder):
    """True se la cartella contiene almeno un file video (anche in sottocartelle)."""
    for _, _, files in os.walk(folder):
        for file in files:
            if not file.startswith(".") and Path(file).suffix.lower() in VIDEO_EXTENSIONS:
                return True
    return False


def get_folders_from_directory(directory):
    """Trova le cartelle release nella directory indicata."""
    folders = [
        path
        for path in Path(directory).iterdir()
        if path.is_dir() and not is_hidden(path) and contains_video(path)
    ]
    return sorted(str(path) for path in folders)


def resolve_release_type(type_str, paths):
    """Determina il tipo di release, verificando che sia coerente con i path."""
    releases_are_folders = bool(paths) and all(os.path.isdir(path) for path in paths)
    releases_are_files = bool(paths) and all(os.path.isfile(path) for path in paths)

    if paths and not releases_are_folders and not releases_are_files:
        raise ValueError("Non è possibile mescolare file e cartelle nello stesso batch.")

    if type_str:
        release_type = ReleaseType(type_str)
    else:
        release_type = ReleaseType.MOVIE_FOLDER if releases_are_folders else ReleaseType.MOVIE_FILE

    if releases_are_folders and release_type not in FOLDER_TYPES:
        raise ValueError(
            f"Il tipo '{release_type.value}' non è valido per le cartelle. "
            f"Usa uno tra: {', '.join(t.value for t in FOLDER_TYPES)}"
        )

    if releases_are_files and release_type not in FILE_TYPES:
        raise ValueError(
            f"Il tipo '{release_type.value}' non è valido per i file. "
            f"Usa uno tra: {', '.join(t.value for t in FILE_TYPES)}"
        )

    return release_type


def process_batch(paths, crew, rename, release_type, id_override=None):
    """Processa una lista di film/serie in batch.

    Un errore su un elemento non interrompe il batch: l'elemento viene
    registrato e si passa al successivo. Anche le uscite effettuate dal
    pacchetto tramite ``exit()`` (SystemExit) vengono intercettate.
    """
    total = len(paths)
    successful = 0
    skipped = []
    failed = []

    if isinstance(release_type, ReleaseType):
        release_type = release_type.value

    print(f"Inizio processamento batch di {total} elementi...")

    for i, path in enumerate(paths, 1):
        print(f"\n{'=' * 60}")
        print(f"PROCESSAMENTO {i}/{total}: {Path(path).name}")
        print(f"{'=' * 60}")

        try:
            release_maker = MakeRelease(crew, rename, release_type, path, id_override)
            release_maker.make_release()
        except KeyboardInterrupt:
            failed.append((path, "interrotto dall'utente"))
            print("\n✗ Batch interrotto dall'utente.")
            break
        except SystemExit as error:
            # exit(0) viene usato dal pacchetto per "annulla/salta", gli altri
            # codici per errori (es. cartella di output già esistente).
            code = 0 if error.code is None else error.code
            if code == 0:
                skipped.append((path, "saltato (nessun dato inserito / annullato)"))
                print(f"↷ Saltato: {Path(path).name}")
            else:
                failed.append((path, f"interrotto con codice {code} (vedi messaggio sopra)"))
                print(f"✗ Errore: {Path(path).name} - uscita con codice {code}")
        except Exception as error:  # noqa: BLE001 - un elemento non deve fermare il batch
            failed.append((path, f"{type(error).__name__}: {error}"))
            print(f"✗ Errore: {Path(path).name} - {error}")
        else:
            successful += 1
            print(f"✓ Completato: {Path(path).name}")

    print(f"\n{'=' * 60}")
    print("RIEPILOGO BATCH")
    print(f"{'=' * 60}")
    print(f"Totale: {total}")
    print(f"Successi: {successful}")
    print(f"Saltati: {len(skipped)}")
    print(f"Errori: {len(failed)}")

    if skipped:
        print("\nElementi saltati:")
        for path, reason in skipped:
            print(f"  - {Path(path).name}: {reason}")

    if failed:
        print("\nFile falliti:")
        for path, error in failed:
            print(f"  - {Path(path).name}: {error}")

    return {
        "total": total,
        "successful": successful,
        "skipped": skipped,
        "failed": failed,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Processamento batch di film e serie TV"
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "-d", "--directory",
        type=str,
        help="Directory contenente i file/cartelle da processare"
    )
    group.add_argument(
        "-f", "--files",
        nargs="+",
        type=str,
        help="Lista di file/cartelle da processare"
    )

    parser.add_argument(
        "-t", "--type",
        type=str,
        choices=[t.value for t in ReleaseType],
        default=None,
        help="Tipo di release (default: movie per i file, movie_folder per le cartelle)"
    )

    parser.add_argument(
        "-r", "--rename",
        default=False,
        action="store_true",
        help="Rinomina in automatico i file seguendo il formato consigliato"
    )

    parser.add_argument(
        "-c", "--crew",
        type=str,
        help="Nome della crew da inserire alla fine del nome del file"
    )

    parser.add_argument(
        "-i", "--id",
        type=str,
        help="ID del titolo su TheMovieDB (applicato a tutti gli elementi)"
    )

    parser.add_argument(
        "--folders-only",
        default=False,
        action="store_true",
        help="Con -d, processa solo le cartelle (non i singoli file)"
    )

    parser.add_argument(
        "-y", "--yes",
        default=False,
        action="store_true",
        help="Non chiedere conferma prima di iniziare"
    )

    args = parser.parse_args()

    if args.folders_only and not args.directory:
        parser.error("--folders-only richiede -d/--directory")

    # Determina i path da processare
    if args.directory:
        if not os.path.exists(args.directory):
            print(f"Errore: Directory {args.directory} non esiste")
            sys.exit(1)

        if args.folders_only:
            paths = get_folders_from_directory(args.directory)
            if not paths:
                print(f"Nessuna cartella con video trovata in {args.directory}")
                sys.exit(0)
        else:
            paths = get_paths_from_directory(args.directory)
            if not paths:
                print(f"Nessun file video trovato in {args.directory}")
                sys.exit(0)
    else:
        paths = args.files
        for path in paths:
            if not os.path.exists(path):
                print(f"Errore: Path {path} non esiste")
                sys.exit(1)

    try:
        release_type = resolve_release_type(args.type, paths)
    except ValueError as error:
        print(f"Errore: {error}")
        sys.exit(1)

    print(f"Trovati {len(paths)} elementi da processare ({release_type.value}):")
    for path in paths:
        print(f"  - {Path(path).name}")

    if args.id and len(paths) > 1:
        print(f"\nATTENZIONE: l'ID TMDB {args.id} verrà applicato a TUTTI i {len(paths)} elementi.")

    # Conferma prima di iniziare
    if not args.yes:
        response = input("\nProcedere con il processamento batch? (y/N): ")
        if response.lower() != "y":
            print("Operazione annullata")
            sys.exit(0)

    # Avvia il processamento batch
    result = process_batch(paths, args.crew, args.rename, release_type, args.id)
    sys.exit(0 if not result["failed"] else 1)
