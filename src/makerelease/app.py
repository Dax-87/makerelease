import os
import re
import shutil
from enum import Enum
from pathlib import Path

from . import constants, images, metadata, post, tag, torrent, utils
from .bitrateviewer import BitrateViewer


class ReleaseType(Enum):
    MOVIE_FILE = "movie"
    MOVIE_FOLDER = "movie_folder"
    TV_SINGLE = "tv_single"
    TV_MULTI = "tv_multi"


FOLDER_TYPES = (ReleaseType.MOVIE_FOLDER, ReleaseType.TV_SINGLE, ReleaseType.TV_MULTI)


def parse_release_type(type_str: str) -> ReleaseType:
    try:
        return ReleaseType(type_str)
    except ValueError:
        raise ValueError(
            f"Invalid release type: {type_str}. Must be one of: "
            f"{', '.join([t.value for t in ReleaseType])}"
        )


class MakeRelease:
    def __init__(
        self,
        crew: str,
        rename: bool,
        type: str,
        path: str,
        id: str,
        auto_mode: bool = False,
        force: bool = False,
        dry_run: bool = False,
    ):
        self.crew = crew
        self.rename = rename
        self.type = parse_release_type(type)
        self.id = id
        self.auto_mode = auto_mode
        self.force = force
        self.dry_run = dry_run

        self.folder_release = self.type in FOLDER_TYPES

        if self.type in (ReleaseType.MOVIE_FILE, ReleaseType.MOVIE_FOLDER):
            self.type_id = "movie"
        else:
            self.type_id = "tv"

        # Check if the path exists and is coherent with the release type
        if not os.path.exists(path):
            raise ValueError(f"Invalid path: {path}. Path does not exist.")
        if self.type == ReleaseType.MOVIE_FILE and not os.path.isfile(path):
            raise ValueError(f"Il tipo '{self.type.value}' richiede un file, non una cartella: {path}")
        if self.folder_release and not os.path.isdir(path):
            raise ValueError(f"Il tipo '{self.type.value}' richiede una cartella, non un file: {path}")

        self.path = path

    def get_file(self) -> str:
        # Switch between the cases of type
        if self.type == ReleaseType.MOVIE_FILE:
            return self.path
        elif self.type == ReleaseType.MOVIE_FOLDER or self.type == ReleaseType.TV_SINGLE:
            movies = utils.get_movies(self.path)
            if not movies:
                raise ValueError(f"Nessun file video supportato trovato in {self.path}")
            return movies[0]
        elif self.type == ReleaseType.TV_MULTI:
            # self.path should contain a directory with multiple seasons
            # return the first episode of the first season
            folders = [folder for folder in utils.get_folders(self.path) if utils.get_movies(folder)]
            if not folders:
                raise ValueError(f"Nessuna stagione con episodi trovata in {self.path}")

            season_folders = [
                folder for folder in folders if re.search(r"(season|stagione|^s\d+)", Path(folder).name, re.I)
            ]
            return utils.get_movies((season_folders or folders)[0])[0]
        else:
            raise ValueError(f"Invalid release type: {self.type}")

    def remove_temporary_files(self):
        for root, dirs, files in os.walk(self.path):
            for file in files:
                if file.startswith("._") or file == ".DS_Store" or file.endswith(".tmp"):
                    os.remove(os.path.join(root, file))

    def _rename_release(self, new_name: str, ext: str) -> None:
        if self.type == ReleaseType.MOVIE_FILE:
            source = self.path
            target = os.path.join(Path(self.path).parent, f"{new_name}{ext}")
        elif self.type == ReleaseType.MOVIE_FOLDER:
            source = self.path
            target = os.path.join(Path(self.path).parent, new_name)
        else:
            print("Rinomina automatica non supportata per le serie TV, salto.")
            return

        if os.path.abspath(source) == os.path.abspath(target):
            return

        if os.path.exists(target):
            raise ValueError(f"Impossibile rinominare: esiste già {target}")

        os.rename(source, target)
        self.path = target
        print(f"Rinominato in: {target}")

    def make_release(self):
        if self.folder_release and not self.dry_run:
            self.remove_temporary_files()

        if os.path.isdir(self.path):
            name = Path(self.path).name
            ext = ""
        else:
            name = Path(self.path).stem
            ext = Path(self.path).suffix

        # Get the file to analyze
        file = self.get_file()

        print("Name:", name)

        title, year = utils.parse_title(name)
        duration = utils.get_duration(file)
        releasesize = utils.get_size(self.path)

        # name = original name of the file
        # file = path of the file to analyze
        # title = parsed title of the movie

        print("\n1. Ricezione dei metadati da TheMovieDB...")

        if self.id and metadata.is_tmdb_id(self.id):
            movie_id = self.id
        else:
            movie_id = metadata.search(title, year, self.type_id, auto_mode=self.auto_mode)

        data = metadata.get(movie_id, self.type_id)
        if not data.get("title"):
            raise ValueError(f"Titolo non disponibile nei metadati TMDB per {movie_id}")

        new_name = tag.parse(file, data["title"], data["year"], self.crew)
        new_name = re.sub(r'[\\/*?:"<>|]', "", new_name).strip()

        if self.dry_run:
            print("\nDRY RUN - nessun file scritto.")
            print("Nome proposto:", new_name)
            return new_name

        if self.rename:
            self._rename_release(new_name, ext)
            if os.path.isdir(self.path):
                name = Path(self.path).name
            else:
                name = Path(self.path).stem
            file = self.get_file()

        if not constants.templates:
            raise ValueError(f"Nessun template trovato nella cartella di configurazione: {constants.config}")

        outputdir = os.path.join(Path(self.path).parent, f"{name}_files")
        if os.path.exists(outputdir):
            if self.force:
                print(f"Cartella {outputdir} esistente, --force: la rimuovo")
                shutil.rmtree(outputdir)
                os.makedirs(outputdir)
            else:
                print(f"Cartella {outputdir} esistente: riprendo il lavoro già fatto")
        else:
            os.makedirs(outputdir)

        report = ""
        report_avinaptic = ""
        # Salta la generazione del grafico del bitrate se non è presente
        # la variabile {{ BITRATE_GRAPH }} nel file template.jinja
        # controllo in anticipo skip_chart per evitare cicli sui template successivi
        skip_chart = True
        for t in constants.templates:
            template = utils.read_file(os.path.join(constants.config, t))

            if "{{ BITRATE_GRAPH }}" in template:
                skip_chart = False

            if "{{ REPORT_MEDIAINFO }}" in template and report == "":
                print("\n2. Generazione del report con MediaInfo...")
                if os.path.exists(os.path.join(outputdir, "report_mediainfo.txt")):
                    print("  |---> File Mediainfo già presente, skip step")
                    report = utils.read_file(os.path.join(outputdir, "report_mediainfo.txt"))
                else:
                    report = post.generate_report(file, outputdir)

            if "{{ REPORT_AVINAPTIC }}" in template and os.name == "nt" and report_avinaptic == "":
                print("2. Generazione del report con AVInaptic...")
                if shutil.which("avinaptic2-cli"):
                    if os.path.exists(os.path.join(outputdir, "report_avinaptic.txt")):
                        print("  |---> File AVInaptic già presente, skip step")
                        report_avinaptic = utils.read_file(os.path.join(outputdir, "report_avinaptic.txt"))
                    else:
                        report_avinaptic = post.generate_avinaptic_report(file, outputdir)
                else:
                    print("Errore: avinaptic2-cli.exe non è stato trovato.")

        print("\n3. Generazione del file torrent...")
        if os.path.exists(os.path.join(outputdir, f"{name}.torrent")):
            print("  |---> File Torrent già presente, skip step")
            magnet = torrent.get_magnet(outputdir, name)
        else:
            magnet = torrent.generate(self.path, outputdir, name)

        print("\n4. Estrazione degli screenshot...")
        screenshots = images.extract_screenshots(file, outputdir)

        # Salta la generazione del grafico del bitrate se non è presente
        # la variabile {{ BITRATE_GRAPH }} nel file template.jinja
        print("\n5. Generazione del grafico del bitrate...")
        if skip_chart:
            print("Operazione saltata.")
        else:
            if os.path.exists(os.path.join(outputdir, "bitrate.png")):
                print("  |---> Grafico già generato, skip step")
            else:
                bitrate = BitrateViewer(file)
                bitrate.analyze()
                bitrate.plot(outputdir)

        upload_func = _upload_function()
        print(f"\n6. Caricamento delle immagini ({upload_func.__name__})...")
        uploaded_imgs = images.upload_with_cache(screenshots, upload_func, outputdir)

        bitrate_img = {}
        if not skip_chart:
            bitrate_img = images.upload_one_with_cache(
                os.path.join(outputdir, "bitrate.png"), upload_func, outputdir
            )

        ep_count = 0
        tree = ""

        if self.folder_release:
            tree = utils.get_tree(self.path)
            if self.type == ReleaseType.TV_SINGLE or self.type == ReleaseType.TV_MULTI:
                ep_count = utils.get_ep_count(self.path)

        print("\n7. Generazione del post...")
        post.generate_text(
            data,
            releasesize,
            duration,
            report,
            report_avinaptic,
            uploaded_imgs,
            bitrate_img,
            magnet,
            outputdir,
            tree,
            ep_count,
        )

        print("\n8. Fine!")

        if self.rename:
            print("\nIl file è stato rinominato con successo.")

        print("\nTITOLO\n->", new_name + "\n")
        return new_name


def _upload_function():
    if utils.get_api_key("imgbly"):
        return images.upload_to_imgbly
    if utils.get_api_key("imgbb"):
        return images.upload_to_imgbb
    return images.upload_to_imgur
