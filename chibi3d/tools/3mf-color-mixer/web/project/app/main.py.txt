"""啟動 3MF 混色調色盤：在本機起一個靜態伺服器並開啟瀏覽器。
  python main.py         啟動網頁（上傳到 claude.ai 請用上傳 app：start.bat / uploader.pyw）
  python main.py 9000    指定 port
  python servers.py      關閉所有本機網頁伺服器（--list 只列出）
啟動時登記在 app/.servers/（servers.py），上傳 app 的「關閉所有本機伺服器」可以一次關掉全部。
"""
import functools
import http.server
import json
import socket
import sys
import threading
import webbrowser
from pathlib import Path

import servers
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
        if self.path == "/api/shutdown":  # 上傳 app 的「關閉所有本機伺服器」用 (servers.py)
            if not self._same_origin():
                return self._json(403, {"ok": False, "message": "拒絕：不是從這個網頁發出的要求"})
            self._json(200, {"ok": True, "message": "已關閉這個本機網頁伺服器"})
            threading.Thread(target=self.server.shutdown, daemon=True).start()  # 回應送出後再關自己
            return
        return self._json(404, {"ok": False, "message": "not found"})

    def end_headers(self):
        # 本機開發時不要快取，改完檔案重新整理就看得到
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def ours(port: int) -> bool:
    """這個 port 上跑的是不是我們的伺服器 (/api/info 有回應)"""
    try:
        servers._call(port, "/api/info", timeout=1.0)
        return True
    except Exception:
        return False


def main() -> None:
    """固定用 8000：瀏覽器把不同 port 當成不同網站，上次的檔案、自訂組合、設定都是分開存的。
    8000 已經是我們的伺服器就直接打開它，不再多開；8000 被別的程式占用才往後找 (會提醒設定分開)。"""
    args = sys.argv[1:]
    if args:
        port = int(args[0])
    elif ours(START_PORT):
        url = f"http://{HOST}:{START_PORT}/"
        print(f"3MF 混色調色盤已經在跑：{url}（直接打開，不再多開一個）")
        webbrowser.open(url)
        return
    else:
        port = find_free_port(START_PORT)
        if port != START_PORT:
            print(f"注意：port {START_PORT} 被別的程式占用，改用 {port}。"
                  f"瀏覽器把不同 port 當成不同網站，上次的檔案、自訂組合、設定會跟 {START_PORT} 的分開。")
    try:  # 「下載專案」用的 zip 更新成目前的內容
        up.build_bundle()
    except Exception as e:
        print(f"（專案 zip 沒有更新：{e}）")
    handler = functools.partial(Handler, directory=str(WEB))
    server = http.server.ThreadingHTTPServer((HOST, port), handler)
    url = f"http://{HOST}:{port}/"
    servers.register(port)

    print(f"3MF 混色調色盤已啟動：{url}")
    print("按 Ctrl+C 停止伺服器（也可以在上傳 app 按「關閉所有本機伺服器」）")
    threading.Timer(0.5, webbrowser.open, args=(url,)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        server.server_close()
        servers.unregister(port)
        print("伺服器已關閉")


if __name__ == "__main__":
    main()
