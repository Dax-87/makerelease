import re

from pymediainfo import MediaInfo

# Codici ISO 639-1/639-2 e nomi inglesi -> codice a 3 lettere usato nelle release
LANGUAGE_MAP = {
    "it": "ITA", "ita": "ITA", "italian": "ITA",
    "en": "ENG", "eng": "ENG", "english": "ENG",
    "fr": "FRA", "fre": "FRA", "fra": "FRA", "french": "FRA",
    "es": "SPA", "spa": "SPA", "spanish": "SPA",
    "de": "GER", "deu": "GER", "ger": "GER", "german": "GER",
    "pt": "POR", "por": "POR", "portuguese": "POR",
    "ru": "RUS", "rus": "RUS", "russian": "RUS",
    "zh": "CHI", "zho": "CHI", "chi": "CHI", "chinese": "CHI",
    "ja": "JPN", "jpn": "JPN", "japanese": "JPN",
    "ko": "KOR", "kor": "KOR", "korean": "KOR",
    "ar": "ARA", "ara": "ARA", "arabic": "ARA",
    "nl": "DUT", "nld": "DUT", "dut": "DUT", "dutch": "DUT",
    "sv": "SWE", "swe": "SWE", "swedish": "SWE",
    "no": "NOR", "nor": "NOR", "norwegian": "NOR",
    "da": "DAN", "dan": "DAN", "danish": "DAN",
    "fi": "FIN", "fin": "FIN", "finnish": "FIN",
    "pl": "POL", "pol": "POL", "polish": "POL",
    "cs": "CZE", "ces": "CZE", "cze": "CZE", "czech": "CZE",
    "hu": "HUN", "hun": "HUN", "hungarian": "HUN",
    "tr": "TUR", "tur": "TUR", "turkish": "TUR",
    "el": "GRE", "ell": "GRE", "gre": "GRE", "greek": "GRE",
    "he": "HEB", "heb": "HEB", "hebrew": "HEB",
    "th": "THA", "tha": "THA", "thai": "THA",
    "hi": "HIN", "hin": "HIN", "hindi": "HIN",
    "ro": "RUM", "ron": "RUM", "rum": "RUM", "romanian": "RUM",
    "uk": "UKR", "ukr": "UKR", "ukrainian": "UKR",
    "bg": "BUL", "bul": "BUL", "bulgarian": "BUL",
    "hr": "HRV", "hrv": "HRV", "croatian": "HRV",
    "sr": "SRP", "srp": "SRP", "serbian": "SRP",
    "sl": "SLV", "slv": "SLV", "slovenian": "SLV",
    "sk": "SLO", "slk": "SLO", "slo": "SLO", "slovak": "SLO",
    "et": "EST", "est": "EST", "estonian": "EST",
    "lv": "LAV", "lav": "LAV", "latvian": "LAV",
    "lt": "LIT", "lit": "LIT", "lithuanian": "LIT",
    "ca": "CAT", "cat": "CAT", "catalan": "CAT",
    "eu": "BAQ", "eus": "BAQ", "baq": "BAQ", "basque": "BAQ",
    "gl": "GAL", "glg": "GAL", "galician": "GAL",
    "fa": "PER", "fas": "PER", "per": "PER", "persian": "PER",
    "id": "IND", "ind": "IND", "indonesian": "IND",
    "vi": "VIE", "vie": "VIE", "vietnamese": "VIE",
    "ms": "MAY", "msa": "MAY", "may": "MAY", "malay": "MAY",
    "tl": "TGL", "tgl": "TGL", "tagalog": "TGL",
}


def get_language(track, default=None):
    """Normalizza la lingua di una traccia in un codice a 3 lettere."""
    candidates = []
    for value in (getattr(track, "language", None), *(getattr(track, "other_language", None) or [])):
        if value:
            candidates.append(str(value))

    for value in candidates:
        code = value.strip().lower().replace("_", "-")
        # Sottotitoli non udenti: "nu-eng", "nu eng", "nueng"
        if code.startswith("nu-") or code.startswith("nu "):
            code = code[3:].strip("- ")
        elif code.startswith("nu") and len(code) > 2:
            code = code[2:]

        if code in LANGUAGE_MAP:
            return LANGUAGE_MAP[code]

        if len(code) == 3 and code.isalpha():
            return code.upper()

        if len(code) == 2 and code.isalpha():
            return code.upper()

    return default


def is_non_hearing(track) -> bool:
    title = (getattr(track, "title", None) or "").upper()
    return bool(re.search(r"\b(SDH|CC)\b", title))


def parse(filename: str, title: str, year: str, crew: str) -> str:
    data = MediaInfo.parse(filename)
    if not isinstance(data, MediaInfo):
        raise ValueError(f"Impossibile leggere i metadati di {filename}")

    tags = {
        "v": "",  # video
        "a": [],  # audio
        "s": [],  # subtitles
    }

    for t in data.tracks:
        if t.track_type == "Video":
            # may not be the height, but the correspondent 16:9 version
            fake_height = int(t.width / (16 / 9))

            # it may be a bit off so round it with 10 pixel tolerance
            resolutions = [576, 720, 1080, 2160]
            for res in resolutions:
                if abs(res - fake_height) < 10:
                    fake_height = res

            formats = {
                "MPEG Video": "MPEG2",
                "MPEG-4 Visual": "XviD",
                "AVC": "H264",
                "HEVC": "H265",
                "VP08": "VP8",
                "VP09": "VP9",
            }
            video_format = formats.get(t.format, t.format)

            if fake_height <= 576:
                tags["v"] += f"SD {video_format}"
            else:
                scan_type = "i" if t.scan_type == "Interlaced" else "p"
                tags["v"] += f"{fake_height}{scan_type} {video_format}"
        elif t.track_type == "Audio":
            lang = get_language(t, "UND")

            channels = get_channels(t.channel_layout) if t.channel_layout else f"{t.channel_s or 2}.0"

            audio_format = t.format.replace("-", "")
            if t.format == "MPEG Audio" and t.format_profile == "Layer 3":
                audio_format = "MP3"

            tags["a"].append((lang, f"{audio_format} {channels}"))
        elif t.track_type == "Text":
            subtitle_lang = get_language(t)
            if subtitle_lang:
                tags["s"].append(f"NU{subtitle_lang}" if is_non_hearing(t) else subtitle_lang)

    # Replace "ITA AC3 5.1 ENG AC3 5.1" with "ITA ENG AC3 5.1"
    channel_lang_map = {}
    for lang, channel in tags["a"]:
        channel_lang_map.setdefault(channel, []).append(lang)

    # Forming the final list of strings
    tags["a"] = [" ".join([*langs, channel]) for channel, langs in channel_lang_map.items()]
    tags["a"] = list(dict.fromkeys(tags["a"]))
    tags["s"] = list(dict.fromkeys(tags["s"]))

    if len(tags["s"]) > 3:
        tags["s"] = "MultiSub"
    else:
        tags["s"] = "Sub " + " ".join(tags["s"]) if tags["s"] else ""

    tag = tags["v"] + " " + " ".join(tags["a"]) + " " + tags["s"]

    if crew:
        tag += f" [{crew}]"

    final_name = f"{title} ({year}) {tag}"

    # Rimuove eventuali virgolette attorno ai codici lingua
    return re.sub(r"'([A-Z]{2,3})'", r"\1", final_name)


# https://discord.com/channels/507666522756349963/519567517069344768/971753081115136021
def get_channels(channels: str) -> str:
    lfe = int("LFE" in channels)
    return f'{len(channels.split(" ")) - lfe}.{lfe}'
