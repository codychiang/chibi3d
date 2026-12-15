"""
webrpc — 網頁和 Python 之間的連線 (只用標準函式庫)。外面看起來只是一般的函式呼叫。

Python 端: 把要給網頁用的函式一個一個標記出來
    app = WebApp(web_dir)

    @app.expose
    def make_model(work_id: str, restart: bool = False) -> dict:
        ...
        raise RpcError("要先選一張概念圖")   # 網頁端變成例外, e.message 就是這句

    app.emit("job_done", {"id": "..."})     # 主動通知網頁
    url = app.start()                       # 背景啟動 (只聽 127.0.0.1、隨機 port)

網頁端: 每個 Python 函式在 api.js 對應一個命名好的 JS 函式 (由 rpc.js 的 call() 實作, 介面程式看不到網址)
    // api.js
    export const makeModel = (workId, restart = false) => call("make_model", { work_id: workId, restart });
    // app.js
    import { makeModel } from "./api.js";
    await makeModel(id);

另一個 Python 程式 (例如小進度條) 也一樣: 用 Client.call 寫成命名好的函式
    def get_mini_state(base): return Client(base).call("mini_state")

底層 (使用者不用管): POST /rpc/<函式名> {"kwargs": {...}} -> {"ok": true, "result": ...}
                      或 {"ok": false, "error": "訊息", "type": "例外類別"};  GET /rpc/_events: 事件推送 (SSE)
只監聽 127.0.0.1; 網頁只能呼叫 @app.expose 標記的函式; file_route 自己決定開放哪些檔案。
"""
import inspect
import json
import mimetypes
import os
import queue
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
JS_CLIENT = os.path.join(HERE, "rpc.js")


class RpcError(Exception):
    """給使用者看的錯誤: 訊息原封不動傳到網頁 (其他例外只傳類別和訊息, 詳細 traceback 留在 Python 端)"""


class WebApp:
    def __init__(self, web_dir, index="index.html", log=None):
        self.web_dir = os.path.abspath(web_dir)
        self.index = index
        self.funcs = {}
        self.file_routes = {}
        self.mounts = {}  # 網址前綴 -> (資料夾, 要插進 HTML </body> 前的字串)
        self.subscribers = []  # 每個 SSE 連線一個 queue
        self.lock = threading.Lock()
        self.on_request = None  # 每個請求都會呼叫 on_request(路徑) (例如記錄「網頁還活著」)
        self.log = log or (lambda s: None)
        self.url = ""

    # ---------- 對外: 註冊
    def expose(self, fn=None, *, name=None):
        """裝飾器: 讓網頁可以呼叫這個函式。@app.expose 或 @app.expose(name="別名")"""
        def reg(f):
            self.funcs[name or f.__name__] = f
            return f
        return reg(fn) if fn else reg

    def file_route(self, path, allow):
        """GET <path>?path=<檔案> 回傳那個檔案; allow(檔案路徑) 回傳 True 才給 (例如只開放作品資料夾)"""
        self.file_routes[path] = allow

    def mount(self, prefix, folder, inject_html=""):
        """把另一個靜態網站資料夾掛在 <prefix> 底下 (例如 /mixer/ -> 3MF 混色調色盤的 web/);
        inject_html: 插進那邊每個 .html 的 </body> 前 (放橋接 script, 不用改對方的專案)"""
        self.mounts["/" + prefix.strip("/") + "/"] = (os.path.abspath(folder), inject_html)

    def emit(self, event, data=None):
        """推送事件給所有開著的網頁 (網頁用 py.on(event, callback) 接收)"""
        msg = f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n".encode("utf-8")
        with self.lock:
            for q in self.subscribers:
                q.put(msg)

    def call(self, name, args=(), kwargs=None):
        """直接在 Python 裡呼叫已註冊的函式 (測試用; 和網頁呼叫走同一套檢查)"""
        fn = self.funcs.get(name)
        if not fn:
            raise RpcError(f"沒有這個函式：{name}")
        try:
            inspect.signature(fn).bind(*args, **(kwargs or {}))
        except TypeError as e:
            raise RpcError(f"{name}() 參數不對：{e}") from None
        return fn(*args, **(kwargs or {}))

    def start(self, port=0, host="127.0.0.1"):
        """背景啟動 HTTP 服務, 回傳網址 (例如 http://127.0.0.1:53212)"""
        self.server = ThreadingHTTPServer((host, port), self._handler())
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://{host}:{self.server.server_address[1]}"
        return self.url

    # ---------- 內部: HTTP
    def _handler(self):
        app = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body, ctype):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _json(self, obj, code=200):
                self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"),
                           "application/json; charset=utf-8")

            def _file(self, path):
                try:
                    with open(path, "rb") as f:
                        b = f.read()
                except OSError:
                    return self.send_error(404)
                ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
                if path.endswith((".js", ".mjs")):
                    ctype = "text/javascript; charset=utf-8"
                elif path.endswith(".glb"):
                    ctype = "model/gltf-binary"
                self._send(200, b, ctype)

            def do_GET(self):
                if app.on_request:
                    app.on_request(urlparse(self.path).path)
                u = urlparse(self.path)
                if u.path == "/rpc/_events":
                    return self._events()
                if u.path == "/rpc/_list":
                    return self._json(sorted(app.funcs))
                if u.path == "/rpc.js":
                    return self._file(JS_CLIENT)
                if u.path in app.file_routes:
                    p = parse_qs(u.query).get("path", [""])[0]
                    return self._file(p) if p and app.file_routes[u.path](p) else self.send_error(403)
                for pre, (folder, inj) in app.mounts.items():
                    if u.path == pre.rstrip("/"):
                        self.send_response(301)
                        self.send_header("Location", pre)
                        self.end_headers()
                        return
                    if u.path.startswith(pre):
                        rel = unquote(u.path[len(pre):]) or "index.html"
                        full = os.path.normpath(os.path.join(folder, rel))
                        if not full.startswith(folder + os.sep) or not os.path.isfile(full):
                            return self.send_error(404)
                        if inj and full.lower().endswith(".html"):
                            with open(full, "rb") as f:
                                html = f.read().decode("utf-8", "replace")
                            i = html.lower().rfind("</body>")
                            html = html[:i] + inj + html[i:] if i >= 0 else html + inj
                            return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
                        return self._file(full)
                rel = unquote(u.path).lstrip("/") or app.index
                full = os.path.normpath(os.path.join(app.web_dir, rel))
                if not full.startswith(app.web_dir + os.sep) or not os.path.isfile(full):
                    return self.send_error(404)
                return self._file(full)

            def do_POST(self):
                if app.on_request:
                    app.on_request(urlparse(self.path).path)
                u = urlparse(self.path)
                if not u.path.startswith("/rpc/"):
                    return self.send_error(404)
                name = u.path[5:]
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    body = json.loads(self.rfile.read(n) or b"{}") if n else {}
                    result = app.call(name, body.get("args") or [], body.get("kwargs") or {})
                    return self._json({"ok": True, "result": result})
                except RpcError as e:
                    return self._json({"ok": False, "error": str(e), "type": "RpcError"})
                except Exception as e:
                    app.log(f"[rpc] {name} 發生錯誤：\n" + traceback.format_exc())
                    return self._json({"ok": False, "error": f"{type(e).__name__}: {e}", "type": type(e).__name__})

            def _events(self):
                """Server-Sent Events: 連線一直開著, app.emit 的事件逐筆寫出去"""
                q = queue.Queue()
                with app.lock:
                    app.subscribers.append(q)
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(b": connected\n\n")
                    self.wfile.flush()
                    while True:
                        try:
                            msg = q.get(timeout=15)
                        except queue.Empty:
                            msg = b": ping\n\n"  # 保持連線
                        self.wfile.write(msg)
                        self.wfile.flush()
                except OSError:
                    pass  # 網頁關了
                finally:
                    with app.lock:
                        if q in app.subscribers:
                            app.subscribers.remove(q)

        return Handler


class Client:
    """Python 端呼叫 WebApp 的函式。請包成命名好的函式再用, 例如 def get_mini_state(base): return Client(base).call("mini_state")"""

    def __init__(self, url, timeout=10):
        self.url, self.timeout = url.rstrip("/"), timeout

    def call(self, name, **kwargs):
        import urllib.request
        body = json.dumps({"kwargs": kwargs}).encode("utf-8")
        req = urllib.request.Request(f"{self.url}/rpc/{name}", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            j = json.loads(r.read().decode("utf-8"))
        if not j.get("ok"):
            raise RpcError(j.get("error"))
        return j.get("result")
