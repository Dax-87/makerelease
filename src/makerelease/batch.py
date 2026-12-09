import argparse
import os
import sys
from pathlib import Path

from . import utils
from .app import MakeRelease, ReleaseType

FILE_TYPES = (ReleaseType.MOVIE_FILE,)
FOLDER_TYPES = (ReleaseType.MOVIE_FOLDER, ReleaseType.TV_SINGLE, ReleaseType.TV_MULTI)


class Tee:
    """Scrive lo stesso output su più stream (console + file di log)."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for stream in self.streams:
            stream.write(data)
            stream.flush()
        return len(data)

    def flush(self):
        for stream in self.streams:
            stream.flush()


def is_hidden(path: Path) -> bool:
    return path.name.startswith(".")


def get_paths_from_directory(directory, extensions=None, recursive: bool = False):
    """Trova i file video nella directory indicata."""
    extensions = extensions or utils.VIDEO_EXTENSIONS
    root = Path(directory)
    candidates = root.rglob("*") if recursive else root.iterdir()

    paths = [
        path
        for path in candidates
        if path.is_file()
        and not is_hidden(path)
        and not any(part.startswith(".") for part in path.relative_to(root).parts)
        and path.suffix.lower() in extensions
        and not utils.is_ignored_file(str(path))
        and not any(part.endswith("_files") for part in path.parts)
    ]
    return sorted(str(path) for path in paths)


def contains_video(folder) -> bool:
    """True se la cartella contiene almeno un file video (anche in sottocartelle)."""
    for root, _, files in os.walk(folder):
        if os.path.basename(root).lower() in utils.IGNORED_DIRS:
            continue
        for file in files:
            if utils.is_video(file) and not utils.is_ignored_file(os.path.join(root, file)):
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


def process_batch(
    paths, crew, rename, release_type, id_override=None, auto_mode=False, force=False, dry_run=False
):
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
            release_maker = MakeRelease(
                crew,
                rename,
                release_type,
                path,
                id_override,
                auto_mode=auto_mode,
                force=force,
                dry_run=dry_run,
            )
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Processamento batch di film e serie TV")

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "-d", "--directory", type=str, help="Directory contenente i file/cartelle da processare"
    )
    group.add_argument("-f", "--files", nargs="+", type=str, help="Lista di file/cartelle da processare")

    parser.add_argument(
        "-t",
        "--type",
        type=str,
        choices=[t.value for t in ReleaseType],
        default=None,
        help="Tipo di release (default: movie per i file, movie_folder per le cartelle)",
    )

    parser.add_argument(
        "-r", "--rename", default=False, action="store_true", help="Rinomina in automatico i file"
    )

    parser.add_argument("-c", "--crew", type=str, help="Nome della crew da inserire alla fine del nome del file")

    parser.add_argument(
        "-i",
        "--id",
        type=str,
        help="ID del titolo su TheMovieDB (consentito solo con un singolo elemento)",
    )

    parser.add_argument(
        "--folders-only",
        default=False,
        action="store_true",
        help="Con -d, processa solo le cartelle (non i singoli file)",
    )

    parser.add_argument(
        "--recursive",
        default=False,
        action="store_true",
        help="Con -d, cerca i file video anche nelle sottocartelle",
    )

    parser.add_argument(
        "--auto",
        default=False,
        action="store_true",
        help="Usa il primo risultato TMDB senza chiedere conferma",
    )

    parser.add_argument(
        "--force",
        default=False,
        action="store_true",
        help="Rigenera la cartella _files anche se esiste già",
    )

    parser.add_argument(
        "--dry-run",
        default=False,
        action="store_true",
        help="Mostra i nomi proposti senza scrivere file",
    )

    parser.add_argument(
        "--log",
        type=str,
        default=None,
        help="Salva l'output del batch in un file di log",
    )

    parser.add_argument(
        "-y", "--yes", default=False, action="store_true", help="Non chiedere conferma prima di iniziare"
    )

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.folders_only and not args.directory:
        parser.error("--folders-only richiede -d/--directory")

    if args.folders_only and args.recursive:
        parser.error("--folders-only e --recursive non possono essere usati insieme")

    # Determina i path da processare
    if args.directory:
        if not os.path.exists(args.directory):
            print(f"Errore: Directory {args.directory} non esiste")
            return 1

        if args.folders_only:
            paths = get_folders_from_directory(args.directory)
            if not paths:
                print(f"Nessuna cartella con video trovata in {args.directory}")
                return 0
        else:
            paths = get_paths_from_directory(args.directory, recursive=args.recursive)
            if not paths:
                print(f"Nessun file video trovato in {args.directory}")
                return 0
    else:
        paths = args.files
        for path in paths:
            if not os.path.exists(path):
                print(f"Errore: Path {path} non esiste")
                return 1

    try:
        release_type = resolve_release_type(args.type, paths)
    except ValueError as error:
        print(f"Errore: {error}")
        return 1

    if args.id and len(paths) > 1:
        print("Errore: -i/--id può essere usato solo con un singolo elemento.")
        print("Per più elementi lascia che venga cercato il titolo su TMDB.")
        return 1

    print(f"Trovati {len(paths)} elementi da processare ({release_type.value}):")
    for path in paths:
        print(f"  - {Path(path).name}")

    # Conferma prima di iniziare
    if not args.yes:
        response = input("\nProcedere con il processamento batch? (y/N): ")
        if response.lower() != "y":
            print("Operazione annullata")
            return 0

    log_file = open(args.log, "w", encoding="utf-8") if args.log else None
    original_stdout = sys.stdout
    if log_file:
        sys.stdout = Tee(original_stdout, log_file)

    try:
        result = process_batch(
            paths,
            args.crew,
            args.rename,
            release_type,
            args.id,
            auto_mode=args.auto,
            force=args.force,
            dry_run=args.dry_run,
        )
    finally:
        sys.stdout = original_stdout
        if log_file:
            log_file.close()

    return 0 if not result["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
