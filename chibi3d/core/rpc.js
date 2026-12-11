// webrpc 的網頁端傳輸層 (內部用)。介面程式不要直接用這個檔案,
// 請用 web_app/web/api.js 裡一個一個命名好的函式 (generate、makeModel、getState…)。
//
// call(name, kwargs)  -> POST /rpc/<name> {"kwargs": {...}}, 回傳 Python 函式的回傳值;
//                        Python 拋出的錯誤變成 PyError 例外
// listen(event, cb)   -> 接收 Python 用 app.emit(event, data) 推送的事件 (EventSource /rpc/_events)

export class PyError extends Error {
  constructor(message, type = "Error") { super(message); this.name = "PyError"; this.type = type; }
}

export async function call(name, kwargs = {}) {
  let r;
  try {
    r = await fetch(`/rpc/${encodeURIComponent(name)}`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kwargs }),
    });
  } catch (e) {
    throw new PyError("連不到本機服務（程式可能已經關閉）", "NetworkError");
  }
  if (!r.ok) throw new PyError(`HTTP ${r.status}`, "HttpError");
  const j = await r.json();
  if (!j.ok) throw new PyError(j.error, j.type);
  return j.result;
}

let source = null;
const handlers = {};
export function listen(event, cb) {
  if (!source) source = new EventSource("/rpc/_events");  // 第一次訂閱才連線; 斷線會自動重連
  if (!handlers[event]) {
    handlers[event] = [];
    source.addEventListener(event, (e) => {
      const data = e.data ? JSON.parse(e.data) : null;
      handlers[event].forEach((f) => f(data));
    });
  }
  handlers[event].push(cb);
}
