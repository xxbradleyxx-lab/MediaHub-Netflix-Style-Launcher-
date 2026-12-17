import json
import os
from pathlib import Path
import requests

DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "MediaHub"
CACHE_PATH = DATA_DIR / "tmdb_cache.json"
API_BASE = "https://api.themoviedb.org/3"
IMG_POSTER_BASE = "https://image.tmdb.org/t/p/w500"
IMG_BACKDROP_BASE = "https://image.tmdb.org/t/p/w1280"


def _load_cache() -> dict:
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_cache(data: dict):
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _auth_headers_and_params(api_key: str) -> tuple[dict, dict]:
    if api_key.startswith("eyJ"):
        return {"Authorization": f"Bearer {api_key}", "accept": "application/json"}, {}
    return {"accept": "application/json"}, {"api_key": api_key}


def fetch_title_metadata(title: str, media_type: str = "movie", raw_path: str = "") -> dict:
    cache = _load_cache()
    cache_key = f"{media_type}:{title.lower()}"
    if cache_key in cache:
        cached = dict(cache[cache_key])
        cached["rawPath"] = raw_path
        cached["filePath"] = ""
        return cached

    api_key = os.environ.get("TMDB_API_KEY", "").strip()
    fallback = {
        "name": title,
        "kicker": "LOCAL FILE" if raw_path else "LIBRARY",
        "meta": "Set TMDB_API_KEY for metadata & trailers" if not api_key else "Not matched on TMDb",
        "tags": "Movie" if media_type == "movie" else "TV Show",
        "desc": raw_path or "Add TMDB_API_KEY to load TMDb synopsis, posters, and trailers.",
        "color": "#294c60" if media_type == "movie" else "#1f363d",
        "posterUrl": "",
        "backdropUrl": "",
        "trailerYtId": "",
        "rawPath": raw_path,
        "filePath": "",
    }

    if not api_key:
        return fallback

    headers, base_params = _auth_headers_and_params(api_key)
    try:
        resp = requests.get(
            f"{API_BASE}/search/{media_type}",
            headers=headers,
            params={**base_params, "query": title},
            timeout=8,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if not results:
            return fallback

        top = results[0]
        tmdb_id = top.get("id")
        name = top.get("title") or top.get("name") or title
        overview = top.get("overview") or "No synopsis available."
        rating = top.get("vote_average")
        date_str = top.get("release_date") or top.get("first_air_date") or ""
        year = date_str[:4]
        poster_path = top.get("poster_path") or ""
        backdrop_path = top.get("backdrop_path") or ""

        trailer_yt_id = ""
        if tmdb_id:
            vid_resp = requests.get(
                f"{API_BASE}/{media_type}/{tmdb_id}/videos",
                headers=headers,
                params=base_params,
                timeout=8,
            )
            if vid_resp.ok:
                videos = vid_resp.json().get("results", [])
                for v in videos:
                    if v.get("site") == "YouTube" and v.get("type") == "Trailer" and v.get("key"):
                        trailer_yt_id = v["key"]
                        break
                if not trailer_yt_id:
                    for v in videos:
                        if v.get("site") == "YouTube" and v.get("key"):
                            trailer_yt_id = v["key"]
                            break

        entry = {
            "name": name,
            "kicker": "TRAILER READY" if trailer_yt_id else ("LOCAL FILE" if raw_path else "TMDB"),
            "meta": " • ".join([p for p in [year, f"{rating:.1f} TMDb" if rating else "", "Trailer" if trailer_yt_id else ""] if p]),
            "tags": "Movie" if media_type == "movie" else "TV Show",
            "desc": overview,
            "color": "#294c60" if media_type == "movie" else "#1f363d",
            "posterUrl": f"{IMG_POSTER_BASE}{poster_path}" if poster_path else "",
            "backdropUrl": f"{IMG_BACKDROP_BASE}{backdrop_path}" if backdrop_path else "",
            "trailerYtId": trailer_yt_id,
            "rawPath": raw_path,
            "filePath": "",
        }
        cache[cache_key] = {k: v for k, v in entry.items() if k not in ("rawPath", "filePath")}
        _save_cache(cache)
        return entry
    except Exception:
        return fallback


def fetch_tv_episode_metadata(show_title: str, season: int, episode: int, raw_path: str) -> dict:
    show_meta = fetch_title_metadata(show_title, "tv", raw_path=raw_path)
    code = f"S{season:02d}E{episode:02d}"

    ep_item = {
        **show_meta,
        "name": f"{code} — {show_title}",
        "meta": f"{show_title} • {code}",
        "tags": f"Season {season} • Episode {episode} • mpv",
        "rawPath": raw_path,
        "filePath": "",
    }

    api_key = os.environ.get("TMDB_API_KEY", "").strip()
    if not api_key:
        return ep_item

    headers, base_params = _auth_headers_and_params(api_key)
    try:
        search_resp = requests.get(
            f"{API_BASE}/search/tv",
            headers=headers,
            params={**base_params, "query": show_title},
            timeout=8,
        )
        if not search_resp.ok:
            return ep_item
        results = search_resp.json().get("results", [])
        if not results:
            return ep_item

        series_id = results[0].get("id")
        if not series_id:
            return ep_item

        ep_resp = requests.get(
            f"{API_BASE}/tv/{series_id}/season/{season}/episode/{episode}",
            headers=headers,
            params=base_params,
            timeout=8,
        )
        if not ep_resp.ok:
            return ep_item

        ep_data = ep_resp.json()
        ep_name = ep_data.get("name")
        ep_overview = ep_data.get("overview")
        still_path = ep_data.get("still_path") or ""

        if ep_name:
            ep_item["name"] = f"{code}: {ep_name}"
        if still_path:
            ep_item["backdropUrl"] = f"{IMG_BACKDROP_BASE}{still_path}"
        if ep_overview:
            ep_item["desc"] = ep_overview
        return ep_item
    except Exception:
        return ep_item
