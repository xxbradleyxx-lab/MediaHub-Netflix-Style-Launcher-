import json
import os
import socket
import subprocess
import time
from pathlib import Path


class MpvController:
    def __init__(self):
        runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
        self.socket_path = str(Path(runtime_dir) / "media_hub_mpv.sock")
        self.proc: subprocess.Popen | None = None

    def play_file(self, file_path: str, audio_only: bool = False):
        if not file_path:
            return
        self.stop()
        Path(self.socket_path).unlink(missing_ok=True)

        cmd = [
            "mpv",
            "--idle=no",
            "--force-window=yes",
            f"--input-ipc-server={self.socket_path}",
            "--hwdec=auto",
        ]
        if audio_only:
            cmd.append("--no-video")
        cmd.append(file_path)

        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        for _ in range(30):
            if os.path.exists(self.socket_path):
                break
            time.sleep(0.03)

    def _send(self, command: list):
        if not os.path.exists(self.socket_path):
            return
        payload = json.dumps({"command": command}) + "\n"
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.25)
                sock.connect(self.socket_path)
                sock.sendall(payload.encode("utf-8"))
        except OSError:
            pass

    def toggle_pause(self):
        self._send(["cycle", "pause"])

    def seek(self, seconds: float):
        self._send(["seek", seconds, "relative"])

    def stop(self):
        self._send(["quit"])
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
        Path(self.socket_path).unlink(missing_ok=True)
