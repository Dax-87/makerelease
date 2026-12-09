import argparse
import sys

from .app import MakeRelease, ReleaseType


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "path",
        metavar="PATH",
        type=str,
        help="Percorso del file o della cartella",
    )

    parser.add_argument(
        "-t",
        "--type",
        type=str,
        choices=[t.value for t in ReleaseType],
        default=ReleaseType.MOVIE_FILE.value,
        help="Tipo di release (default: movie)",
    )

    parser.add_argument(
        "-r",
        "--rename",
        default=False,
        action="store_true",
        help="Rinomina in automatico il file seguendo il formato consigliato",
    )

    parser.add_argument(
        "-c",
        "--crew",
        type=str,
        help="Nome della crew da inserire alla fine del nome del file",
    )

    parser.add_argument(
        "-i",
        "--id",
        type=str,
        help="ID del titolo su TheMovieDB",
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
        help="Mostra il nome proposto senza scrivere file",
    )

    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    try:
        release_maker = MakeRelease(
            crew=args.crew,
            rename=args.rename,
            type=args.type,
            path=args.path,
            id=args.id,
            auto_mode=args.auto,
            force=args.force,
            dry_run=args.dry_run,
        )
        release_maker.make_release()
    except KeyboardInterrupt:
        print("\nOperazione annullata.")
        return 130
    except SystemExit as error:
        return int(error.code) if isinstance(error.code, int) else 0
    except Exception as error:
        print(f"\nErrore: {error}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
