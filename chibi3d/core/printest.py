"""
列印估算: 讀 STL 算體積、表面積, 估耗材克數、每色用量、材料費。只用標準函式庫。

估算方式 (FDM 一般設定):
  外殼體積 ≈ 表面積 × 殼厚 (牆 + 頂 / 底, 預設 1.2 mm), 不超過總體積
  用料體積 = 外殼 + 填充率 × (總體積 − 外殼)
  克數 = 用料體積 × 密度 (PLA 1.24 g/cm³)
每色用量依表面佔比分配 (多色模型的顏色都在表面, 內部用第一個槽位或主色, 這裡只做粗估)。
不含: 支撐、換色清料 (AMS purge)、底座 / 裙邊。實際以切片軟體為準。
"""
import os
import struct

DENSITY = {"PLA": 1.24, "PETG": 1.27, "ABS": 1.04}


def stl_stats(path):
    """(體積 cm³, 表面積 cm²)。支援 binary 與 ASCII STL"""
    with open(path, "rb") as f:
        data = f.read()
    tris = []
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        if 84 + n * 50 == len(data):  # binary
            it = struct.iter_unpack("<12fH", data[84:84 + n * 50])
            tris = (t[3:12] for t in it)
    if not tris:  # ASCII
        vals = [tuple(map(float, line.split()[1:4])) for line in data.decode("utf-8", "replace").splitlines()
                if line.strip().startswith("vertex")]
        tris = (vals[i] + vals[i + 1] + vals[i + 2] for i in range(0, len(vals) - 2, 3))
    vol = area = 0.0
    for ax, ay, az, bx, by, bz, cx, cy, cz in tris:
        # 有號四面體體積 (以原點為頂點) 加總 = 封閉網格體積
        vol += (ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)) / 6.0
        ux, uy, uz = bx - ax, by - ay, bz - az
        vx, vy, vz = cx - ax, cy - ay, cz - az
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        area += 0.5 * (nx * nx + ny * ny + nz * nz) ** 0.5
    return abs(vol) / 1000.0, area / 100.0  # mm³ -> cm³, mm² -> cm²


def estimate(volume_cm3, area_cm2, share=None, palette=None, infill=0.15, shell_mm=1.2,
             material="PLA", price_per_kg=600.0):
    """回傳 {"grams", "cost", "colors": [{"color", "grams"}], ...}"""
    shell = min(volume_cm3, area_cm2 * shell_mm / 10.0)
    used = shell + infill * max(0.0, volume_cm3 - shell)
    grams = used * DENSITY.get(material, 1.24)
    colors = []
    if share and palette:
        tot = sum(share) or 1.0
        colors = [{"color": c, "grams": round(grams * s / tot, 1)} for c, s in zip(palette, share)]
    return {"grams": round(grams, 1), "cost": round(grams * price_per_kg / 1000.0, 1),
            "volume_cm3": round(volume_cm3, 1), "area_cm2": round(area_cm2, 1),
            "infill": infill, "material": material, "price_per_kg": price_per_kg, "colors": colors}


def cached_stats(stl_path, cache):
    """同一個 STL (路徑 + 大小 + 修改時間) 只算一次; cache 是呼叫端的 dict"""
    try:
        st = os.stat(stl_path)
    except OSError:
        return None
    key = f"{stl_path}|{st.st_size}|{int(st.st_mtime)}"
    if key not in cache:
        cache[key] = stl_stats(stl_path)
    return cache[key]
