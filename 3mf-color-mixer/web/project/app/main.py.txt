"""啟動 3MF 混色調色盤：在本機起一個靜態伺服器並開啟瀏覽器。
  python main.py         啟動網頁（網頁上有「上傳到 claude.ai」按鈕，上傳由 upload_claude_ai.py 處理）
  python main.py 9000    指定 port
"""
import functools
import http.server
import json
import socket
import sys
import threading
import webbrowser
from pathlib import Path

import upload_claude_ai as up

WEB = Path(__file__).resolve().parent.parent / "web"  # 網頁檔在 ../web
HOST = "127.0.0.1"
START_PORT = 8000


def find_free_port(start: int, tries: int = 50) -> int:
    for port in range(start, start + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((HOST, port))
                return port
            except OSError:
                continue
    raise RuntimeError(f"找不到可用的 port（{start}~{start + tries - 1}）")


class Handler(http.server.SimpleHTTPRequestHandler):
    def _json(self, code: int, obj: dict) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _same_origin(self) -> bool:
        # 擋掉其他網站偷偷對本機發出的要求：一定要同源，而且要帶自訂標頭（跨站時瀏覽器會先問、這裡不回應）
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        return self.headers.get("X-Mix3mf") == "1" and (origin is None or origin == f"http://{host}")

    def do_GET(self):
        if self.path == "/api/info":
            if not self._same_origin():
                return self._json(403, {"ok": False})
            return self._json(200, {"upload": up.claude_available(), "url": up.ARTIFACT_URL,
                                    "files": [rel for rel, _ in up.upload_files()]})
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/upload":
            return self._json(404, {"ok": False, "message": "not found"})
        if not self._same_origin():
            return self._json(403, {"ok": False, "message": "拒絕：不是從這個網頁發出的要求"})
        res = up.open_upload_window()
        print(res["message"], flush=True)
        return self._json(200, res)

    def end_headers(self):
        # 本機開發時不要快取，改完檔案重新整理就看得到
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main() -> None:
    args = sys.argv[1:]
    port = int(args[0]) if args else find_free_port(START_PORT)
    try:  # 「下載專案」用的 zip 更新成目前的內容
        up.build_bundle()
    except Exception as e:
        print(f"（專案 zip 沒有更新：{e}）")
    handler = functools.partial(Handler, directory=str(WEB))
    server = http.server.ThreadingHTTPServer((HOST, port), handler)
    url = f"http://{HOST}:{port}/"

    print(f"3MF 混色調色盤已啟動：{url}")
    print("按 Ctrl+C 停止伺服器")
    threading.Timer(0.5, webbrowser.open, args=(url,)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
