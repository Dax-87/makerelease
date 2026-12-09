import json
import os
import sys
from datetime import datetime
from typing import Callable, Dict, List

import ffmpeg
from pymediainfo import MediaInfo

from . import constants
from .api import imgbb, imgbly, imgur

CACHE_FILENAME = "images.json"


def extract_screenshots(path: str, outputdir: str) -> List[str]:
    images: List[str] = []

    duration = MediaInfo.parse(path).tracks[0].duration  # type: ignore
    if duration is None:
        raise ValueError(f"Durata non disponibile per {path}")
    movie_ms = int(duration)

    with open(constants.screenshots, encoding="utf-8") as f:
        timecodes = f.read().splitlines()

    for time in timecodes:
        if not time:
            continue

        try:
            t = datetime.strptime(time, "%H:%M:%S")
        except ValueError:
            print(f"Il timestamp '{time}' non è nel formato valido HH:MM:SS")
            continue

        timecode_ms = (t.hour * 60 * 60 + t.minute * 60 + t.second) * 1000

        # check if timecode is shorter than film duration
        if timecode_ms > movie_ms:
            break

        name = time.replace(":", ".") + ".png"
        target = os.path.join(outputdir, name)
        if os.path.exists(target):
            print(f"  |---> Screenshot {name} già presente, skip step")
        else:
            generate_thumbnail(path, outputdir, name, time)
        images.append(target)

    return images


def generate_thumbnail(
    filename: str,
    outputdir: str,
    outputfile: str,
    time: str,
) -> None:
    args = {}
    if is_anamorphic(filename):
        args = {"vf": "scale=iw*sar:ih"}

    try:
        (
            ffmpeg.input(filename, ss=time)
            .output(os.path.join(outputdir, outputfile), vframes=1, **args)
            .overwrite_output()
            .run(capture_stdout=True, capture_stderr=True)
        )
    except ffmpeg.Error as e:
        print(e.stderr.decode(), file=sys.stderr)
        raise


def is_anamorphic(path: str) -> bool:
    data = MediaInfo.parse(path)
    if not isinstance(data, MediaInfo):
        raise ValueError(f"Impossibile leggere i metadati di {path}")

    for track in data.tracks:
        if track.track_type == "Video":
            try:
                return float(track.pixel_aspect_ratio) != 1
            except (TypeError, ValueError):
                return False

    return False


def _load_cache(outputdir: str) -> Dict[str, Dict[str, str]]:
    cache_file = os.path.join(outputdir, CACHE_FILENAME)
    try:
        with open(cache_file, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_cache(outputdir: str, cache: Dict[str, Dict[str, str]]) -> None:
    cache_file = os.path.join(outputdir, CACHE_FILENAME)
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)


def upload_with_cache(
    paths: List[str], upload_func: Callable[[str], Dict[str, str]], outputdir: str
) -> List[Dict[str, str]]:
    """Carica le immagini riusando i risultati già salvati in ``images.json``."""
    cache = _load_cache(outputdir)
    results = []

    for path in paths:
        key = os.path.basename(path)
        if cache.get(key, {}).get("full"):
            print(f"  |---> {key} già caricata, riuso il link salvato")
            results.append(cache[key])
            continue

        result = upload_func(path)
        if result.get("full"):
            cache[key] = result
            _save_cache(outputdir, cache)
        results.append(result)

    return results


def upload_one_with_cache(path: str, upload_func: Callable[[str], Dict[str, str]], outputdir: str) -> Dict[str, str]:
    return upload_with_cache([path], upload_func, outputdir)[0]


def upload_to_imgbb(path: str) -> Dict[str, str]:
    if get_filesize(path) > 32:
        print(
            f"Lo screenshot: {os.path.basename(path)} - {get_filesize(path)} MB \nsupera la massima dimensione supportata da ImgBB (32 MB), effettuo il caricamento con ImgBly"
        )
        return imgbly.upload_image(path)
    return imgbb.upload_image(path)


def upload_to_imgur(path: str) -> Dict[str, str]:
    if get_filesize(path) > 10:
        print(
            f"Lo screenshot: {os.path.basename(path)} - {round(get_filesize(path), 2)} MB \nsupera la massima dimensione supportata da Imgur (10 MB), effettuo il caricamento con ImgBly"
        )
        return imgbly.upload_image(path)
    return imgur.upload_image(path)


def upload_to_imgbly(path: str) -> Dict[str, str]:
    if get_filesize(path) > 50:
        print(
            f"Lo screenshot: {os.path.basename(path)} - {round(get_filesize(path), 2)} MB \nsupera la massima dimensione supportata da ImgBly (50 MB), effettuare il caricamento manualmente, puoi usare https://www.imagebam.com/\n"
        )
        return {"full": "", "thumb": ""}
    else:
        return imgbly.upload_image(path)


def get_filesize(path: str) -> float:
    return os.path.getsize(path) / 1024 / 1024
