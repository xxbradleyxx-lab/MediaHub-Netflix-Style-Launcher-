import re
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".m4v"}
PHOTO_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
MUSIC_EXTS = {".mp3", ".flac", ".ogg", ".m4a", ".wav"}

BASE_DIR = Path.home() / "MediaHub"
FOLDERS = {
    "movies": BASE_DIR / "Movies",
    "tv": BASE_DIR / "TV Shows",
    "home_videos": BASE_DIR / "Home Videos",
    "home_photos": BASE_DIR / "Home Photos",
    "music": BASE_DIR / "Music",
}

EPISODE_RE = re.compile(r"^(.*?)[.\s_-]*[sS](\d{1,2})[eE](\d{1,2})(?:[.\s_-]+(.*))?$")
SEASON_DIR_RE = re.compile(r"^season\s*\d+$", re.IGNORECASE)


def ensure_folders():
    for folder in FOLDERS.values():
        folder.mkdir(parents=True, exist_ok=True)


def clean_title(raw: str) -> str:
    stem = Path(raw).stem
    for token in [
        "1080p", "2160p", "4k", "bluray", "blu-ray",
        "web-dl", "webrip", "x264", "x265", "hevc", "aac", "dts"
    ]:
        stem = re.sub(rf"\b{re.escape(token)}\b", "", stem, flags=re.IGNORECASE)
    cleaned = stem.replace(".", " ").replace("_", " ").strip(" -")
    return cleaned or Path(raw).stem


def _show_name_from_path(file_path: Path, prefix_before_se: str) -> str:
    tv_root = FOLDERS["tv"].resolve()
    resolved = file_path.resolve()

    try:
        rel_parts = resolved.relative_to(tv_root).parts
    except ValueError:
        rel_parts = ()

    # Expected: (<Show Name>, S01E01.mp4) or (<Show Name>, Season 01, S01E01.mp4)
    if len(rel_parts) >= 2:
        show_folder = rel_parts[0]
        if not SEASON_DIR_RE.match(show_folder.strip()):
            return clean_title(show_folder)

    cleaned_prefix = clean_title(prefix_before_se)
    if cleaned_prefix:
        return cleaned_prefix

    parent = resolved.parent
    if SEASON_DIR_RE.match(parent.name.strip()) and parent.parent != tv_root:
        return clean_title(parent.parent.name)

    return clean_title(parent.name) if parent != tv_root else "Unknown Show"


def parse_tv_episode(file_path: Path) -> dict | None:
    m = EPISODE_RE.match(file_path.stem)
    if not m:
        return None
    prefix, season_str, ep_str, _tail = m.groups()
    season = int(season_str)
    episode = int(ep_str)
    code = f"S{season:02d}E{episode:02d}"
    show_title = _show_name_from_path(file_path, prefix or "")

    return {
        "showTitle": show_title,
        "season": season,
        "episode": episode,
        "code": code,
        "rawPath": str(file_path.resolve()),
        "fileName": file_path.name,
    }


def scan_tv_shows(tv_dir: Path | None = None) -> dict[str, list[dict]]:
    root = (tv_dir or FOLDERS["tv"]).resolve()
    root.mkdir(parents=True, exist_ok=True)
    shows: dict[str, list[dict]] = {}

    for f in sorted(root.rglob("*")):
        if f.is_file() and f.suffix.lower() in VIDEO_EXTS:
            ep = parse_tv_episode(f)
            if ep:
                shows.setdefault(ep["showTitle"], []).append(ep)

    for show_title in shows:
        shows[show_title].sort(key=lambda x: (x["season"], x["episode"]))

    return shows


def scan_local_media() -> dict:
    ensure_folders()
    result = {
        "movies": [],
        "tv_shows": scan_tv_shows(FOLDERS["tv"]),
        "home_videos": [],
        "home_photos": [],
        "music": [],
    }

    for f in sorted(FOLDERS["movies"].iterdir()):
        if f.is_file() and f.suffix.lower() in VIDEO_EXTS:
            result["movies"].append({
                "title": clean_title(f.name),
                "rawPath": str(f.resolve()),
                "ext": f.suffix.lower(),
            })

    for f in sorted(FOLDERS["home_videos"].iterdir()):
        if f.is_file() and f.suffix.lower() in VIDEO_EXTS:
            resolved = str(f.resolve())
            result["home_videos"].append({
                "name": clean_title(f.name),
                "meta": f"Local {f.suffix.upper().lstrip('.')}",
                "tags": "Home Video • mpv",
                "desc": f"File: {f.name}",
                "color": "#1d5c63",
                "rawPath": resolved,
                "filePath": "",
                "trailerYtId": "",
            })

    for f in sorted(FOLDERS["home_photos"].iterdir()):
        if f.is_file() and f.suffix.lower() in PHOTO_EXTS:
            resolved_path = f.resolve()
            result["home_photos"].append({
                "name": clean_title(f.name),
                "meta": f"Photo • {f.suffix.upper().lstrip('.')}",
                "tags": "Home Photo • Viewer",
                "desc": f"File: {f.name}",
                "color": "#2b5876",
                "rawPath": str(resolved_path),
                "filePath": resolved_path.as_uri(),
                "trailerYtId": "",
            })

    for f in sorted(FOLDERS["music"].iterdir()):
        if f.is_file() and f.suffix.lower() in MUSIC_EXTS:
            resolved = str(f.resolve())
            result["music"].append({
                "name": clean_title(f.name),
                "meta": f"Audio • {f.suffix.upper().lstrip('.')}",
                "tags": "Music • mpv",
                "desc": f"File: {f.name}",
                "color": "#4a1c7a",
                "rawPath": resolved,
                "filePath": "",
                "trailerYtId": "",
            })

    return result

    for f in sorted(FOLDERS["music"].iterdir()):
        if f.is_file() and f.suffix.lower() in MUSIC_EXTS:
            resolved = str(f.resolve())
            result["music"].append({
                "name": clean_title(f.name),
                "meta": f"Audio • {f.suffix.upper().lstrip('.')}",
                "tags": "Music • mpv",
                "desc": f"File: {f.name}",
                "color": "#4a1c7a",
                "rawPath": resolved,
                "filePath": "",
                "trailerYtId": "",
            })

    return result
