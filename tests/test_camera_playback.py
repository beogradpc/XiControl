"""Regressions for recording redirects, bounded caching, and closing a live view while it connects."""
import http.server
import os
import sys
import threading
from unittest.mock import patch

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from xc import camera  # noqa: E402


def test_recording_redirect_direct_file_and_cache_budget():
    film = b"\x00\x00\x00\x14ftypisom" + bytes(100)
    segments = {"/clips/p0": b"G" + b"0" * 187, "/clips/p1": b"G" + b"1" * 187}

    class Server(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path == "/event":
                self.send_response(302)
                self.send_header("Location", "/clips/index")
                self.end_headers()
                return
            body = segments.get(self.path)
            status = 200
            if self.path == "/clips/index":
                body = b"#EXTM3U\n#EXTINF:1,\np0\n#EXTINF:1,\np1\n#EXT-X-ENDLIST\n"
            elif self.path == "/direct":
                body = film
                if self.headers.get("Range") == "bytes=8-11":
                    body, status = body[8:12], 206
            if body is None:
                self.send_error(404)
                return
            self.send_response(status)
            if status == 206:
                self.send_header("Content-Range", f"bytes 8-11/{len(film)}")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    bridge = camera.WebRtcBridge(lambda _: None)
    try:
        url = bridge.recording_url(lambda: base + "/direct")
        assert url.endswith("/video.mp4") and requests.get(url, timeout=3).content == film
        partial = requests.get(url, headers={"Range": "bytes=8-11"}, timeout=3)
        assert partial.status_code == 206 and partial.content == film[8:12]
        with patch.object(camera, "RECORDING_CACHE_BYTES", 188):
            url = bridge.recording_url(lambda: base + "/event")
            for n in (1, 0, 1):
                piece = requests.get(url.rsplit("/", 1)[0] + f"/{n}.ts", timeout=3)
                assert piece.content == segments[f"/clips/p{n}"]
                assert bridge._cache_bytes <= 188
    finally:
        bridge.stop()
        server.shutdown()
        server.server_close()


def test_close_while_webrtc_offer_is_pending():
    started, release, stopped = threading.Event(), threading.Event(), []
    bridge = camera.WebRtcBridge(lambda _: (object(), "camera", object()))

    def offer(*args):
        started.set()
        assert release.wait(3)
        return "answer", "late-session"

    def ask():
        try:
            bridge.answer("cam", "offer")
        except camera.CameraError:
            return
        raise AssertionError("closed viewer received an answer")

    from concurrent.futures import ThreadPoolExecutor
    try:
        with patch.object(camera, "start_webrtc", offer), patch.object(
                camera, "stop_webrtc", side_effect=lambda *args: stopped.append(args[3])), ThreadPoolExecutor(1) as pool:
            result = pool.submit(ask)
            assert started.wait(3)
            bridge.close_session("cam")
            release.set()
            result.result(3)
            assert not bridge.sessions and stopped == ["late-session"]
    finally:
        release.set()
        bridge.stop()


if __name__ == "__main__":
    for test in (test_recording_redirect_direct_file_and_cache_budget, test_close_while_webrtc_offer_is_pending):
        test()
        print("ok ", test.__name__)
