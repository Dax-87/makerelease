import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

from .api import themoviedb as tmdb

COUNTRIES_FILE = Path(__file__).with_name("countries_ISO_3166-1_alpha2.json")


class MetadataError(Exception):
    """Errore non recuperabile nella fase di metadati."""


def get_keys(type: str) -> Tuple[str, str]:
    if type == "movie":
        title_key = "title"
        release_date_key = "release_date"
    elif type == "tv":
        title_key = "name"
        release_date_key = "first_air_date"
    else:
        raise ValueError("Invalid type")
    return title_key, release_date_key


def search(title: str, year: str, type: str, auto_mode: bool = False) -> str:
    results = tmdb.search_movie(title, year, type)

    title_key, release_date_key = get_keys(type)

    # Alcuni releaser dopo il titolo in italiano mettono anche quello originale
    # Se la ricerca fallisce, provo a cercare solo il primo
    if results["total_results"] == 0 and "-" in title:
        results = tmdb.search_movie(title.split("-")[0], year, type)

    if results["total_results"] == 0:
        print("\nNessun risultato.")

        if auto_mode:
            raise MetadataError(f"Nessun risultato TMDB per '{title}' ({year})")

        id = input("Inserisci manualmente un ID di TMDB (lascia vuoto per terminare lo script): ")
        return id if is_tmdb_id(id) else exit(0)

    first = results["results"][0]

    if auto_mode:
        release_date = first.get(release_date_key) or "n.d."
        print("Modalità automatica - Selezionato:", first[title_key], f"({str(release_date)[:4]})")
        return first["id"]

    if results["total_results"] == 1:
        print(
            "Risultato:",
            first[title_key],
            f"({str(first.get(release_date_key) or 'n.d.')[:4]})",
        )

        choice = input("\nSe il risultato è sbagliato, inserisci un ID di TMDB [lascia vuoto per confermare]: ")
        if is_tmdb_id(choice):
            return choice

        return first["id"]

    print("\nHo trovato", results["total_results"], "risultati:\n")

    id = 1
    for result in results["results"]:
        release_date = result[release_date_key] if result.get(release_date_key) else "n.d."
        print(f"[{id}] {result[title_key]} ({release_date[:4]})")
        id += 1

    choice = input(
        "\nSeleziona un film inserendo il numero della scelta (1, 2, ...) o un ID di TMDB con prefisso id: (es. id:123) [default: 1]: "
    )
    if choice.startswith("id:") and is_tmdb_id(choice[3:], True):
        return choice[3:]

    value = check_input(choice, id)
    print("Film selezionato:", results["results"][value - 1][title_key] + "\n")

    return results["results"][value - 1]["id"]


def get(id: str, type: str) -> Dict:
    title_key, release_date_key = get_keys(type)

    try:
        data = tmdb.get_movie(id, type)
    except Exception as error:
        raise MetadataError(f"Impossibile recuperare il titolo TMDB {id}: {error}") from error

    with open(COUNTRIES_FILE, encoding="utf-8") as file:
        country_codes = json.load(file)

    countries: List[str] = []
    for country in data.get("production_countries") or []:
        iso_code = country.get("iso_3166_1", "")
        countries.append(country_codes.get(iso_code, iso_code))

    genres: List[str] = [genre["name"] for genre in data.get("genres") or []]

    cast: List[Dict[str, str]] = list((data.get("credits") or {}).get("cast") or [])[:10]

    director: List[str] = [
        crew["name"] for crew in ((data.get("credits") or {}).get("crew") or []) if crew.get("job") == "Director"
    ]

    trailer = ""
    for video in (data.get("videos") or {}).get("results") or []:
        if video.get("type") == "Trailer" and video.get("site") == "YouTube":
            trailer = "https://www.youtube.com/watch?v=" + video["key"]
            break

    poster = "https://image.tmdb.org/t/p/w500" + data["poster_path"] if data.get("poster_path") else ""

    return {
        "tmdb_url": f"https://www.themoviedb.org/{type}/" + str(data["id"]),
        "title": data.get(title_key) or "",
        "year": _extract_year(data.get(release_date_key)),
        "poster_url": poster,
        "original_title": data.get("original_" + title_key) or "",
        "director": ", ".join(director),
        "country": ", ".join(countries),
        "genre": ", ".join(genres),
        "cast": cast,
        "plot": data.get("overview") or "",
        "trailer": trailer,
    }


def _extract_year(release_date) -> str:
    if not release_date:
        return ""
    try:
        return str(datetime.strptime(str(release_date)[:10], "%Y-%m-%d").year)
    except ValueError:
        return str(release_date)[:4] if str(release_date)[:4].isdigit() else ""


def check_input(choice: str, max: int, default: int = 1) -> int:
    values = range(1, max)

    if not choice or not choice.strip():
        return default

    try:
        response = int(choice.strip())
    except ValueError:
        print(f"Scelta non valida. Seleziono {default}")
        return default

    if response in values:
        return response

    print(f"Scelta non valida. Seleziono {default}")
    return default


def is_tmdb_id(string: str, silent: bool = False) -> bool:
    if string and string.isdigit():
        return True

    if not silent and string:
        print("ERRORE: Non è un ID di TMDB valido.")

    return False
