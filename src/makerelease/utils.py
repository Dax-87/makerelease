import json
import os
from typing import List, Tuple

import PTN
from pymediainfo import MediaInfo

from . import constants, post

VIDEO_EXTENSIONS = (".avi", ".mkv", ".mp4", ".mov", ".wmv", ".m4v", ".ts", ".m2ts")
IGNORED_DIRS = {"sample", "samples", "extras", "featurettes"}


def get_api_key(key: str) -> str:
    try:
        with open(constants.keys, encoding="utf-8") as f:
            keys = json.load(f)
    except (OSError, ValueError):
        return ""
    return keys.get(key, "") or ""


def is_video(file: str) -> bool:
    return file.lower().endswith(VIDEO_EXTENSIONS)


def is_ignored_file(path: str) -> bool:
    parent = os.path.basename(os.path.dirname(path)).lower()
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    return parent in IGNORED_DIRS or stem == "sample"


def get_movies(path: str) -> List[str]:
    return [
        os.path.join(path, f)
        for f in sorted(os.listdir(path))
        if os.path.isfile(os.path.join(path, f))
        and is_video(f)
        and not is_ignored_file(os.path.join(path, f))
    ]


def get_folders(path: str) -> List[str]:
    return [
        os.path.join(path, f)
        for f in sorted(os.listdir(path))
        if os.path.isdir(os.path.join(path, f)) and not f.startswith(".")
    ]


def get_size(path: str) -> int:
    if os.path.isfile(path):
        return os.path.getsize(path)
    elif os.path.isdir(path):
        total = 0
        for root, dirs, files in os.walk(path):
            for f in files:
                fp = os.path.join(root, f)
                total += os.path.getsize(fp)
        return total
    else:
        raise Exception(f"Path {path} non trovato")


def get_tree(path: str) -> str:
    # get all files and folders recursively
    # and output them in a tree structure
    tree = []
    for root, dirs, files in os.walk(path):
        dirs.sort()
        files.sort()
        level = root.replace(path, "").count(os.sep)
        indent = " " * 4 * level
        tree.append(f"{indent}{os.path.basename(root)}/")
        subindent = " " * 4 * (level + 1)
        for f in files:
            file_path = os.path.join(root, f)

            size = get_size(file_path)
            pretty_size = post.sizeof_fmt(size)

            if is_video(f):
                duration = get_duration(file_path)
                runtime = post.parse_runtime(duration)

                file_info = f"{runtime}, {pretty_size}"
            else:
                file_info = pretty_size

            tree.append(f"{subindent}{f} ({file_info})")

    return "\n".join(tree)


def get_ep_count(path: str) -> int:
    ep_count = 0

    for root, _, files in os.walk(path):
        if os.path.basename(root).lower() in IGNORED_DIRS:
            continue
        for file in files:
            file_path = os.path.join(root, file)
            if is_video(file) and not is_ignored_file(file_path):
                ep_count += 1

    return ep_count


def read_file(file: str) -> str:
    if not os.path.exists(file):
        raise Exception(f"File {file} non trovato")

    with open(file, encoding="utf-8") as f:
        return f.read()


def parse_title(filename: str) -> Tuple[str, str]:
    try:
        filename_parsed = PTN.parse(filename)
    except Exception:
        filename_parsed = {}

    title = filename_parsed.get("title") or os.path.splitext(os.path.basename(filename))[0]
    year = filename_parsed.get("year", "")

    return title, str(year) if year else ""


def get_duration(path: str) -> int:
    tracks = MediaInfo.parse(path).tracks  # type: ignore
    duration = tracks[0].duration if tracks else None  # type: ignore
    if duration is None:
        raise ValueError(f"Durata non disponibile per {path}")
    return int(duration) // 60000
