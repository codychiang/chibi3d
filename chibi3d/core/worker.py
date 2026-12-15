"""
worker — 主程式和 AI 子程序 (在 venv 裡執行) 之間的連線。外面看起來只是一般的函式呼叫。只用標準函式庫。

AI 程式 (子程序) 這邊: 用命名好的函式回報, 不用自己 print 協定
    from worker import report_step, report_detail, report_image, report_result
    report_step(3, 4, "載入生圖模型")
    report_detail("【AI 運算】第 1/2 張")
    report_image({"path": "...png", "score": 100})
    report_result({"images": [...]})

主程式這邊: 一個函式跑完, 拿回結果; 失敗變成 WorkerError 例外 (帶白話原因)
    from worker import run_worker, WorkerError
    try:
        result = run_worker(cmd, env=env, on_step=lambda i, n, msg: ..., on_image=lambda info: ...)
    except WorkerError as e:
        print(e.why, e.fix)

底層 (使用者不用管): 子程序每行印 "STEP 3 4 說明" / "DETAIL 文字" / "ACTIVITY {json}" / "IMAGE {json}" / "RESULT {json}"。
imgTo3d 的 img2print.py 印的是同一套 (STEP 寫成 PROGRESS), 所以 run_worker 也能直接跑它。
"""
import json
import os
import subprocess
import threading
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import errors  # noqa: E402  白話錯誤原因

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# ================================================================ 子程序這邊 (AI 程式)
_SAY_LOCK = threading.Lock()


def _say(line):
    with _SAY_LOCK:  # 背景執行緒 (讀模型 / 心跳) 也會回報: 一行一次寫完, 不會兩行黏在一起
        sys.stdout.write(f"{line}\n")
        sys.stdout.flush()  # 一定要 flush, 不然主程式要等很久才讀得到


def report_step(i, total, msg):
    """進入第 i 步 (共 total 步)"""
    _say(f"PROGRESS {i} {total} {msg}")


def report_detail(msg):
    """這一步裡正在做的事 (建議加標籤:【下載】【載入】【AI 運算】【計算】)"""
    _say(f"DETAIL {msg}")


def report_image(info):
    """一張圖完成 (介面馬上顯示): {"path", "seed", "index", "score", ...}"""
    _say("IMAGE " + json.dumps(info, ensure_ascii=False))


def report_result(result):
    """全部完成, 回傳給主程式的結果 (run_worker 的回傳值)"""
    _say("RESULT " + json.dumps(result, ensure_ascii=False))


def report_activity(info):
    """心跳: {"cpu", "cores", "gpu", "vram", "vram_total"} (通常用 img2print.start_heartbeat 自動送)"""
    _say("ACTIVITY " + json.dumps(info))


# ================================================================ 主程式這邊
class WorkerError(Exception):
    """子程序失敗。code: 結束碼; tail: 最後的輸出; why / fix: 白話原因和建議 (認不出來時是 None)"""

    def __init__(self, code, tail, stopped=False):
        self.code, self.tail, self.stopped = code, tail, stopped
        self.why, self.fix = errors.explain(tail)
        self.last = errors.last_error_line(tail)
        super().__init__("已停止" if stopped else (self.why or self.last or f"exit {code}"))


def run_worker(cmd, env=None, on_step=None, on_detail=None, on_activity=None, on_image=None, on_output=None,
               on_start=None, stopped=lambda: False):
    """執行子程序直到結束, 回傳它 report_result 的結果。
    on_step(i, total, msg) / on_detail(msg) / on_activity(dict) / on_image(dict): 收到回報時呼叫
    on_output(line): 一般輸出 (不是回報的行, 例如套件的警告)
    on_start(proc): 子程序啟動後呼叫 (拿去給「停止」按鈕 terminate 用)
    stopped(): 回傳 True 表示使用者按了停止 (失敗時丟出 WorkerError(stopped=True))
    失敗 (結束碼不是 0, 或沒有回報結果) -> WorkerError"""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW,
                            text=True, encoding="utf-8", errors="replace", bufsize=1)
    if on_start:
        on_start(proc)
    result, tail = None, []
    for line in proc.stdout:
        line = line.rstrip("\r\n")
        if not line:
            continue
        kind, _, rest = line.partition(" ")
        try:
            if kind == "PROGRESS":
                i, total, msg = rest.split(" ", 2)
                on_step and on_step(int(i), int(total), msg)
            elif kind == "DETAIL":
                on_detail and on_detail(rest)
            elif kind == "ACTIVITY":
                on_activity and on_activity(json.loads(rest))
            elif kind == "IMAGE":
                on_image and on_image(json.loads(rest))
            elif kind == "RESULT":
                result = json.loads(rest)
            else:
                raise ValueError
            continue
        except ValueError:
            pass  # 格式不對: 當一般輸出
        tail.append(line)
        del tail[:-60]
        on_output and on_output(line)
    code = proc.wait()
    if code != 0 or result is None:
        raise WorkerError(code or 1, tail, stopped=stopped())
    return result
