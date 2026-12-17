import sys
import threading
import time
from pathlib import Path

import sdl2
from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWebEngineWidgets import QWebEngineView

from mpv_player import MpvController
from scanner import scan_local_media
from tmdb_client import fetch_title_metadata, fetch_tv_episode_metadata


class TrailerPlayerWindow(QWebEngineView):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Trailer Player")
        self.resize(960, 540)

    def load_trailer(self, yt_id: str, title: str):
        self.setWindowTitle(f"Trailer — {title}")
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
          <style>
            html, body {{ margin: 0; padding: 0; width: 100%; height: 100%; background: #000; overflow: hidden; }}
            iframe {{ width: 100%; height: 100%; border: 0; }}
          </style>
        </head>
        <body>
          <iframe
            src="https://www.youtube.com/embed/{yt_id}?autoplay=1&rel=0&playsinline=1"
            allow="autoplay; encrypted-media; picture-in-picture"
            allowfullscreen>
          </iframe>
        </body>
        </html>
        """
        self.setHtml(html, QUrl("http://localhost/"))
        self.show()

    def stop_trailer(self):
        self.setHtml("")
        self.hide()


class AppBridge(QObject):
    action = Signal(str)
    controllerStatus = Signal(str)
    musicStateChanged = Signal(bool)

    def __init__(self, trailer_win: TrailerPlayerWindow):
        super().__init__()
        self._trailer_win = trailer_win
        self._mpv = MpvController()
        self._music_playing = False

    @Slot(str, str)
    def playTrailer(self, yt_id: str, title: str):
        if yt_id:
            self._mpv.stop()
            self._trailer_win.load_trailer(yt_id, title)

    @Slot()
    def stopTrailer(self):
        self._trailer_win.stop_trailer()

    @Slot(str, str)
    def playLocalMedia(self, raw_path: str, category: str):
        if not raw_path:
            return
        self._trailer_win.stop_trailer()
        is_music = category == "music"
        self._mpv.play_file(raw_path, audio_only=is_music)
        if is_music:
            self._music_playing = True
            self.musicStateChanged.emit(True)

    @Slot()
    def togglePlayback(self):
        self._mpv.toggle_pause()
        self._music_playing = not self._music_playing
        self.musicStateChanged.emit(self._music_playing)

    @Slot(float)
    def seekMedia(self, delta_seconds: float):
        self._mpv.seek(delta_seconds)

    @Slot()
    def stopAllMedia(self):
        self._trailer_win.stop_trailer()
        self._mpv.stop()
        self._music_playing = False
        self.musicStateChanged.emit(False)


def build_library_payload() -> dict:
    scanned = scan_local_media()

    starter_movies = ["Dune: Part Two", "Blade Runner 2049", "Interstellar", "The Old Guard"]
    starter_tv = ["Severance", "The Bear", "Andor"]

    movie_entries = [
        fetch_title_metadata(m["title"], "movie", m["rawPath"]) for m in scanned["movies"]
    ]
    if not movie_entries:
        movie_entries = [fetch_title_metadata(title, "movie") for title in starter_movies]

    tv_rows = []
    first_tv_featured = None
    for show_title, episodes in scanned["tv_shows"].items():
        by_season: dict[int, list[dict]] = {}
        for ep in episodes:
            by_season.setdefault(ep["season"], []).append(ep)

        for season_num in sorted(by_season.keys()):
            ep_cards = [
                fetch_tv_episode_metadata(
                    show_title=ep["showTitle"],
                    season=ep["season"],
                    episode=ep["episode"],
                    raw_path=ep["rawPath"],
                )
                for ep in by_season[season_num]
            ]
            if first_tv_featured is None and ep_cards:
                first_tv_featured = ep_cards[0]
            tv_rows.append({
                "title": f"{show_title} — Season {season_num}",
                "category": "tv",
                "items": ep_cards,
            })

    if not tv_rows:
        starter_tv_items = [fetch_title_metadata(title, "tv") for title in starter_tv]
        first_tv_featured = starter_tv_items[0] if starter_tv_items else None
        tv_rows.append({
            "title": "TV Shows (~/MediaHub/TV Shows/<Show>/S01E01.mp4)",
            "category": "tv",
            "items": starter_tv_items,
        })

    spotlight = movie_entries[:2] + ([first_tv_featured] if first_tv_featured else [])

    rows = [
        {"title": "Movies (TMDb + Trailers)", "category": "movies", "items": movie_entries},
        *tv_rows,
    ]

    if scanned["home_videos"]:
        rows.append({"title": "Home Videos", "category": "home_videos", "items": scanned["home_videos"]})
    else:
        rows.append({
            "title": "Home Videos",
            "category": "home_videos",
            "items": [{
                "name": "Add videos to ~/MediaHub/Home Videos",
                "meta": "Folder Ready",
                "tags": "Home Video",
                "desc": "Drop MP4/MKV files into ~/MediaHub/Home Videos.",
                "color": "#1d5c63",
                "rawPath": "",
                "filePath": "",
                "trailerYtId": "",
            }],
        })

    if scanned["home_photos"]:
        rows.append({"title": "Home Photos", "category": "home_photos", "items": scanned["home_photos"]})
    else:
        rows.append({
            "title": "Home Photos",
            "category": "home_photos",
            "items": [{
                "name": "Add photos to ~/MediaHub/Home Photos",
                "meta": "Folder Ready",
                "tags": "Home Photo",
                "desc": "Drop JPG/PNG files into ~/MediaHub/Home Photos.",
                "color": "#2b5876",
                "rawPath": "",
                "filePath": "",
                "trailerYtId": "",
            }],
        })

    if scanned["music"]:
        rows.append({"title": "Music", "category": "music", "items": scanned["music"]})
    else:
        rows.append({
            "title": "Music",
            "category": "music",
            "items": [{
                "name": "Add audio to ~/MediaHub/Music",
                "meta": "Folder Ready",
                "tags": "Music",
                "desc": "Drop MP3/FLAC files into ~/MediaHub/Music.",
                "color": "#4a1c7a",
                "rawPath": "",
                "filePath": "",
                "trailerYtId": "",
            }],
        })

    return {
        "spotlight": spotlight,
        "rows": rows,
        "home_photos": scanned["home_photos"],
    }


def controller_loop(bridge: AppBridge, stop_event: threading.Event):
    if sdl2.SDL_Init(sdl2.SDL_INIT_GAMECONTROLLER | sdl2.SDL_INIT_EVENTS) != 0:
        bridge.controllerStatus.emit("Keyboard active")
        return

    controller = None
    DEADZONE = 20000
    REPEAT_DELAY = 0.17
    last_move = 0.0
    prev_buttons = {}

    def try_open():
        nonlocal controller
        for i in range(sdl2.SDL_NumJoysticks()):
            if sdl2.SDL_IsGameController(i):
                controller = sdl2.SDL_GameControllerOpen(i)
                if controller:
                    raw = sdl2.SDL_GameControllerName(controller)
                    name = raw.decode("utf-8", errors="ignore") if raw else "Gamepad"
                    bridge.controllerStatus.emit(f"Gamepad: {name}")
                    return
        bridge.controllerStatus.emit("Keyboard + Gamepad Ready")

    try_open()

    edge_map = {
        sdl2.SDL_CONTROLLER_BUTTON_A: "SELECT",
        sdl2.SDL_CONTROLLER_BUTTON_B: "BACK",
        sdl2.SDL_CONTROLLER_BUTTON_X: "TOGGLE_MUSIC",
        sdl2.SDL_CONTROLLER_BUTTON_Y: "OPEN_SEARCH",
        sdl2.SDL_CONTROLLER_BUTTON_LEFTSHOULDER: "PREV_NAV",
        sdl2.SDL_CONTROLLER_BUTTON_RIGHTSHOULDER: "NEXT_NAV",
    }

    while not stop_event.is_set():
        ev = sdl2.SDL_Event()
        while sdl2.SDL_PollEvent(ev):
            if ev.type == sdl2.SDL_CONTROLLERDEVICEADDED and controller is None:
                try_open()
            elif ev.type == sdl2.SDL_CONTROLLERDEVICEREMOVED and controller is not None:
                sdl2.SDL_GameControllerClose(controller)
                controller = None
                try_open()

        if controller:
            now = time.monotonic()
            lx = sdl2.SDL_GameControllerGetAxis(controller, sdl2.SDL_CONTROLLER_AXIS_LEFTX)
            ly = sdl2.SDL_GameControllerGetAxis(controller, sdl2.SDL_CONTROLLER_AXIS_LEFTY)
            dl = sdl2.SDL_GameControllerGetButton(controller, sdl2.SDL_CONTROLLER_BUTTON_DPAD_LEFT)
            dr = sdl2.SDL_GameControllerGetButton(controller, sdl2.SDL_CONTROLLER_BUTTON_DPAD_RIGHT)
            du = sdl2.SDL_GameControllerGetButton(controller, sdl2.SDL_CONTROLLER_BUTTON_DPAD_UP)
            dd = sdl2.SDL_GameControllerGetButton(controller, sdl2.SDL_CONTROLLER_BUTTON_DPAD_DOWN)

            if now - last_move >= REPEAT_DELAY:
                if dl or lx < -DEADZONE:
                    bridge.action.emit("LEFT")
                    last_move = now
                elif dr or lx > DEADZONE:
                    bridge.action.emit("RIGHT")
                    last_move = now
                elif du or ly < -DEADZONE:
                    bridge.action.emit("UP")
                    last_move = now
                elif dd or ly > DEADZONE:
                    bridge.action.emit("DOWN")
                    last_move = now

            for btn, act in edge_map.items():
                pressed = bool(sdl2.SDL_GameControllerGetButton(controller, btn))
                if pressed and not prev_buttons.get(btn, False):
                    bridge.action.emit(act)
                prev_buttons[btn] = pressed

        time.sleep(0.016)

    if controller:
        sdl2.SDL_GameControllerClose(controller)
    sdl2.SDL_Quit()


def main():
    app = QGuiApplication(sys.argv)
    trailer_win = TrailerPlayerWindow()
    bridge = AppBridge(trailer_win)

    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("appBridge", bridge)

    qml_file = Path(__file__).parent / "ui.qml"
    engine.load(QUrl.fromLocalFile(str(qml_file)))
    if not engine.rootObjects():
        bridge.stopAllMedia()
        sys.exit(-1)

    root_obj = engine.rootObjects()[0]
    payload = build_library_payload()
    root_obj.setProperty("spotlightData", payload["spotlight"])
    root_obj.setProperty("allRowsData", payload["rows"])
    root_obj.setProperty("homePhotosData", payload["home_photos"])

    stop_event = threading.Event()
    t = threading.Thread(target=controller_loop, args=(bridge, stop_event), daemon=True)
    t.start()

    try:
        code = app.exec()
    finally:
        stop_event.set()
        t.join(timeout=1.0)
        bridge.stopAllMedia()
        trailer_win.close()

    sys.exit(code)


if __name__ == "__main__":
    main()
