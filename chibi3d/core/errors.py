"""
把轉換程式的錯誤 (Python traceback 最後幾行) 翻成一般人看得懂的原因和解法。只用標準函式庫。

介面顯示 explain() 的結果, 完整訊息仍然在執行日誌裡。
新增規則: 在 RULES 加一筆 (要比對的字串們, 原因, 解法); 由上往下比對, 第一個符合的就用。
"""

RULES = [
    (("TRELLIS 雲端：免費額度用完",),
     "TRELLIS 雲端的免費額度用完了（Hugging Face ZeroGPU）",
     "在「環境設定」填 Hugging Face token（用自己帳號的額度，PRO 帳號額度更多），或等額度恢復再試；也可以先改用本機的混元 3D"),
    (("TRELLIS 雲端：連不上",),
     "連不上 Hugging Face（沒有網路或對方暫時有問題）",
     "確認網路正常後再試；不能上網時改用本機的混元 3D 或 TripoSR"),
    (("TRELLIS 雲端：Space 暫停", "TRELLIS 雲端：超過"),
     "TRELLIS 雲端暫時不能用（Space 暫停、啟動中或排隊太久）",
     "過幾分鐘再試；急的話改用本機的混元 3D"),
    (("TRELLIS 雲端：",),
     "TRELLIS 雲端轉換失敗",
     "看執行日誌的訊息；可以重試，或改用本機的混元 3D"),
    (("OutOfMemoryError", "CUDA out of memory", "out of memory", "DefaultCPUAllocator"),
     "記憶體不足（顯示卡或電腦記憶體）",
     "關掉其他吃記憶體的程式；生圖改用 SD Turbo、解析度 512；轉 3D 改用「快速預覽」或 TripoSR；還是不行就把運算裝置改成 CPU"),
    (("No space left", "Errno 28", "磁碟空間不足", "not enough space"),
     "硬碟空間不足",
     "清出空間（AI 模型放在 venv 的 models 資料夾，混元 3D 約 32 GB），或把輸出資料夾換到別的磁碟"),
    (("LocalEntryNotFoundError", "outgoing traffic has been disabled", "local_files_only"),
     "沒有網路，而且這個模型還沒下載過",
     "連上網路後再試一次；模型只有第一次需要下載"),
    (("ConnectionError", "MaxRetryError", "getaddrinfo", "Temporary failure in name resolution", "ReadTimeout",
      "ConnectTimeout", "SSLError", "RemoteDisconnected", "HTTPError", "Connection reset"),
     "網路連線失敗，模型下載不了",
     "檢查網路（公司網路可能擋 huggingface.co），稍後再試；已下載的部分會保留，不用從頭下載"),
    (("ModuleNotFoundError", "No module named", "ImportError", "DLL load failed"),
     "Python 套件缺少或損壞",
     "按右下角「環境設定」→「建立 / 修復套件」"),
    (("PermissionError", "Errno 13", "Access is denied", "存取被拒"),
     "沒有權限寫入檔案",
     "輸出資料夾換到「文件」底下，或關掉正在開啟這些檔案的程式（例如切片軟體）"),
    (("zero-size array", "找不到主體", "empty mask", "max() arg is an empty sequence"),
     "概念圖去背後找不到角色",
     "換一張概念圖（選適合度高的），或重新產生；描述裡加上「白色背景、全身」"),
    (("torch.cuda", "CUDA error", "cudnn", "no kernel image"),
     "顯示卡驅動或 CUDA 有問題",
     "更新 NVIDIA 驅動程式；或先把運算裝置改成 CPU"),
]


def explain(lines):
    """lines: 轉換程式最後輸出的幾行。回傳 (原因, 解法); 認不出來回傳 (None, None)"""
    text = "\n".join(lines or [])
    for keys, why, fix in RULES:
        if any(k in text for k in keys):
            return why, fix
    return None, None


def last_error_line(lines):
    """traceback 的最後一行 (例如 'ValueError: ...'), 給日誌、回報用"""
    for line in reversed(lines or []):
        s = line.strip()
        if s and ("Error" in s or "Exception" in s) and not s.startswith("File "):
            return s[:300]
    return ""
