"""
to_blend — 用 Blender 處理 Chibi3D 的 3D 作品: 存成 Blender 專案、拍 3D 模型照、拍 3D 模型 360° 影片、匯出其他格式。
在 Blender 裡執行 (不是 venv); --out / --render / --video / --export 可以一次給好幾個:

    blender.exe --background --factory-startup --python to_blend.py -- \
        --npz <name_key>_mesh.npz --full <name_key>_full.glb [--base <底座 ams.glb>] --name 作品名 --out 作品.blend

.blend 裡面:
  - 「<作品名>_分色」: 完整解析度網格 (npz), 每種印材一個材質 (印材1 #RRGGBB …), 每個三角形照分色結果指定材質
    -> 在 Blender 改材質顏色就是改印材顏色
  - 「<作品名>_全彩」: 預覽用的全彩模型 (頂點顏色, 已減面), 預設隱藏
  - 「<作品名>_底座」: 有加底座 / 掛環時才有, 分色預覽 (已減面), 預設隱藏
單位是 mm (1 Blender 單位 = 1 mm), Z 朝上, 底部在 z = 0 附近。另外有地板、三盞太陽光 (主光 / 補光 / 輪廓光)、
掛在「轉盤中心」底下的相機 (時間軸 1~120 格繞模型一圈, 直接按算動畫就是 360° 影片), 算圖用 EEVEE、Standard 色彩。
存檔不壓縮: 混色調色盤 (web/mixer/js/blend.js) 也讀得了。

進度用和 core/worker.py 相同的格式印到 stdout (Blender 的 Python 沒有這個專案的路徑, 所以這裡自己印)。
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector


def _say(line):
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def report_step(i, total, msg):
    _say(f"PROGRESS {i} {total} {msg}")


def report_detail(msg):
    _say(f"DETAIL {msg}")


def report_result(result):
    _say("RESULT " + json.dumps(result, ensure_ascii=False))


def fail(msg):
    _say(msg)
    sys.exit(1)


def args():
    import argparse
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--npz", required=True)
    ap.add_argument("--full", default="")
    ap.add_argument("--base", default="")
    ap.add_argument("--name", default="Chibi3D")
    ap.add_argument("--out", default="", help="存成 .blend")
    ap.add_argument("--render", default="", help="拍 3D 模型照 .png")
    ap.add_argument("--video", default="", help="拍 3D 模型 360° 影片 .mp4")
    ap.add_argument("--export", default="", help="匯出模型 .usdz / .fbx / .obj / .glb")
    ap.add_argument("--angles", default="", help="上架素材: 多角度 3D 模型照 + 四格拼圖, 存進這個資料夾")
    ap.add_argument("--share", default="", help="互動 3D 分享網頁 .html (單一檔案)")
    ap.add_argument("--meta", default="", help="分享網頁標題下面的說明 (尺寸、顏色數…)")
    return ap.parse_args(argv)


def use_nodes(m):
    if bpy.app.version < (5, 0):  # 5.0 起材質一定用節點, 這個屬性只剩棄用警告
        m.use_nodes = True


def srgb_to_linear(c):
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for x in list(coll):
            coll.remove(x)


def filament_materials(palette):
    mats = []
    for i, rgb in enumerate(palette):
        hexs = "#%02X%02X%02X" % tuple(int(x) for x in rgb)
        m = bpy.data.materials.new(f"印材{i + 1} {hexs}")
        lin = srgb_to_linear(np.asarray(rgb, float))
        use_nodes(m)
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (*lin, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.55
        m.diffuse_color = (*lin, 1.0)  # 實體 (Solid) 檢視也看得到印材顏色
        mats.append(m)
    return mats


def vertex_color_material(name, attr):
    m = bpy.data.materials.new(name)
    use_nodes(m)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = attr
    vc.location = (-300, 300)
    if bsdf:
        nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.6
    return m


def build_ams(npz, name):
    d = np.load(npz, allow_pickle=False)
    V = np.asarray(d["vertices"], np.float32)
    F = np.asarray(d["faces"], np.int32)
    labels = np.asarray(d["labels"], np.int32)
    palette = np.asarray(d["palette"], np.uint8).reshape(-1, 3)
    report_detail(f"【載入】{len(F):,} 個三角形、{len(palette)} 種印材")
    me = bpy.data.meshes.new(f"{name}_分色")
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.ravel())
    me.loops.add(len(F) * 3)
    me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, len(F) * 3, 3, dtype=np.int32))
    for m in filament_materials(palette):
        me.materials.append(m)
    me.polygons.foreach_set("material_index", np.clip(labels, 0, len(palette) - 1))
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    ob = bpy.data.objects.new(f"{name}_分色", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def import_glb(path, obj_name, mat_name):
    """匯入 trimesh 輸出的 GLB (頂點顏色), 轉回和 npz 一樣的座標 (mm, Z 朝上), 套上讀頂點顏色的材質"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes:
        return None
    ob = meshes[0]
    # trimesh 直接寫 Z 朝上的座標, Blender 匯入時當成 glTF 的 Y 朝上又轉了一次 -> 轉回來
    mw = ob.matrix_world.copy()
    for o in new:
        if o is not ob:
            bpy.data.objects.remove(o, do_unlink=True)
    ob.parent = None
    ob.matrix_world = Matrix.Rotation(-math.pi / 2, 4, "X") @ mw
    ob.name = ob.data.name = obj_name
    attrs = [a.name for a in ob.data.color_attributes]
    ob.data.materials.clear()
    if attrs:
        ob.data.materials.append(vertex_color_material(mat_name, attrs[0]))
    return ob


def bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def _world(sc, gray=0.06, strength=1.0):
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")
    w = sc.world
    try:
        bg = w.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value = (gray, gray, gray, 1)
        bg.inputs["Strength"].default_value = strength
    except Exception:
        w.color = (gray, gray, gray)


def _sun(name, energy, rx, rz, angle=8):
    lt = bpy.data.lights.new(name, "SUN")
    lt.energy = energy
    lt.angle = math.radians(angle)  # 影子邊緣柔一點
    ob = bpy.data.objects.new(name, lt)
    ob.rotation_euler = (math.radians(rx), 0, math.radians(rz))
    bpy.context.scene.collection.objects.link(ob)
    return ob


def setup_scene(target, frames=120):
    """單位 mm、三點打光 (太陽光: 和距離無關, mm 尺度也不用調瓦數)、地板、相機 + 360° 轉盤動畫、算圖設定"""
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.length_unit = "MILLIMETERS"
    sc.unit_settings.scale_length = 0.001  # 1 Blender 單位 = 1 mm
    lo, hi = bounds([target])
    c = (lo + hi) / 2
    size = max((hi - lo).length, 1.0)

    # 地板: 淺灰攝影棚地面, 接住影子
    floor_me = bpy.data.meshes.new("地板")
    r = size * 15
    floor_me.from_pydata([(c.x - r, c.y - r, lo.z), (c.x + r, c.y - r, lo.z), (c.x + r, c.y + r, lo.z),
                          (c.x - r, c.y + r, lo.z)], [], [(0, 1, 2, 3)])
    fm = bpy.data.materials.new("地板")
    use_nodes(fm)
    bsdf = fm.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.55, 0.55, 0.57, 1)
        bsdf.inputs["Roughness"].default_value = 0.9
    fm.diffuse_color = (0.55, 0.55, 0.57, 1)
    floor_me.materials.append(fm)
    floor = bpy.data.objects.new("地板", floor_me)
    sc.collection.objects.link(floor)

    _sun("主光", 3.2, 50, 35)
    _sun("補光", 1.0, 65, -110, angle=25)
    _sun("輪廓光", 2.2, 60, 180)
    _world(sc, 0.08, 1.0)

    # 相機掛在「轉盤中心」底下: 中心轉一圈 = 相機繞模型一圈 (時間軸 1~frames)
    pivot = bpy.data.objects.new("轉盤中心", None)
    pivot.location = c
    sc.collection.objects.link(pivot)
    cam = bpy.data.objects.new("相機", bpy.data.cameras.new("相機"))
    cam.data.lens = 60
    cam.data.clip_start = size * 0.01
    cam.data.clip_end = size * 100
    sc.collection.objects.link(cam)
    cam.parent = pivot
    cam.location = Vector((0.0, -1.0, 0.5)).normalized() * size * 2.1
    cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.frame_start, sc.frame_end = 1, frames
    sc.render.fps = 24
    pivot.rotation_euler = (0, 0, 0)
    pivot.keyframe_insert("rotation_euler", index=2, frame=1)
    pivot.rotation_euler = (0, 0, math.radians(360) * frames / (frames + 1))  # 最後一格不和第一格重複, 循環播放才順
    pivot.keyframe_insert("rotation_euler", index=2, frame=frames)
    _linear_keys(pivot)
    sc.frame_set(1)

    # 算圖: EEVEE、正方形、印材顏色照原色 (Standard, 不用 AgX 把顏色變淡)
    engines = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        if eng in engines:
            sc.render.engine = eng
            break
    sc.render.resolution_x = sc.render.resolution_y = 1600
    sc.render.resolution_percentage = 100
    try:
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
    except Exception:
        pass

    # 存檔後打開就是「材質預覽」, 而且鏡頭對準模型
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type != "VIEW_3D":
                continue
            for sp in area.spaces:
                if sp.type != "VIEW_3D":
                    continue
                sp.shading.type = "MATERIAL"
                sp.clip_start = size * 0.001
                sp.clip_end = size * 100
                r3 = sp.region_3d
                if r3:
                    r3.view_location = c
                    r3.view_distance = size * 1.6
    return size


def _linear_keys(ob):
    """轉盤等速 (預設是頭尾變慢的貝茲曲線); Blender 5 的動畫資料分層了, 兩種寫法都試"""
    ad = ob.animation_data
    if not ad or not ad.action:
        return
    curves = []
    act = ad.action
    if hasattr(act, "fcurves"):
        try:
            curves = list(act.fcurves)
        except Exception:
            curves = []
    if not curves and hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    curves += list(bag.fcurves)
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def smooth(ob, angle=40):
    """平滑著色, 但超過 angle 度的折角保持銳利 (不然低多邊形的面看得到一格一格)"""
    me = ob.data
    try:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(angle))
    except Exception:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))


def render_still(path):
    sc = bpy.context.scene
    sc.frame_set(1)
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def render_video(path, size=720):
    """360° 旋轉影片 (MP4 H.264)。Blender 會在檔名後面加格數, 先輸出成暫存名稱再改名"""
    import glob
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = size
    ims = sc.render.image_settings
    if hasattr(ims, "media_type"):  # Blender 5: 影片要先選 media_type
        ims.media_type = "VIDEO"
    ims.file_format = "FFMPEG"
    ff = sc.render.ffmpeg
    ff.format = "MPEG4"
    ff.codec = "H264"
    try:
        ff.constant_rate_factor = "HIGH"
    except Exception:
        pass
    tmp = os.path.join(os.path.dirname(path), "_chibi3d_render_")
    for f in glob.glob(tmp + "*"):
        os.remove(f)
    sc.render.filepath = tmp
    report_detail(f"【計算】{sc.frame_end} 格，{size}×{size}")
    bpy.ops.render.render(animation=True)
    out = sorted(glob.glob(tmp + "*"))
    if not out:
        fail("Blender 沒有產生影片檔")
    if os.path.exists(path):
        os.remove(path)
    os.replace(out[-1], path)


def _still_settings(size):
    sc = bpy.context.scene
    ims = sc.render.image_settings
    if hasattr(ims, "media_type"):  # 影片之後要切回圖片
        ims.media_type = "IMAGE"
    ims.file_format = "PNG"
    sc.render.resolution_x = sc.render.resolution_y = size


ANGLES = [("01_主圖_斜前方", 35), ("02_正面", 0), ("03_側面", 90), ("04_背面", 180)]


def render_angles(folder, size=1200):
    """上架素材: 斜前方 (主圖)、正面、側面、背面四張, 再拼成一張四格圖。相機轉盤改成固定角度 (動畫拿掉)"""
    sc = bpy.context.scene
    pivot = bpy.data.objects.get("轉盤中心")
    if pivot is None:
        fail("場景裡沒有轉盤中心")
    pivot.animation_data_clear()
    _still_settings(size)
    os.makedirs(folder, exist_ok=True)
    paths = []
    for j, (name, deg) in enumerate(ANGLES):
        report_detail(f"【計算】{name}（{j + 1}/{len(ANGLES)}）")
        pivot.rotation_euler = (0, 0, math.radians(deg))
        p = os.path.join(folder, name + ".png")
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        paths.append(p)
    # 四格拼圖 (Blender 的像素是由下往上排: 上面那排放在後半段)
    imgs = [bpy.data.images.load(p) for p in paths]
    w, h = imgs[0].size
    px = []
    for im in imgs:
        a = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(a)
        px.append(a.reshape(h, w, 4))
    grid = np.concatenate([np.concatenate([px[2], px[3]], axis=1),   # 下排: 側面、背面
                           np.concatenate([px[0], px[1]], axis=1)],  # 上排: 主圖、正面
                          axis=0)
    out = bpy.data.images.new("四格", w * 2, h * 2, alpha=True)
    out.pixels.foreach_set(grid.ravel())
    gp = os.path.join(folder, "05_四格拼圖.png")
    out.filepath_raw = gp
    out.file_format = "PNG"
    out.save()
    return paths + [gp]


def _palette_hex(ob):
    """材質名稱「印材N #RRGGBB」裡的色碼 (和 npz 的調色盤一樣, 不用再從線性色換回來)"""
    out = []
    for m in ob.data.materials:
        tag = (m.name.split("#")[-1] if m and "#" in m.name else "")[:6]
        out.append("#" + tag if len(tag) == 6 else "#CCCCCC")
    return out


def write_share(ob, path, title, meta, target_faces=120_000):
    """互動 3D 分享網頁: 分色模型減面到約 12 萬面 -> 頂點 / 三角形 / 印材編號 base64, 連同 three.js 塞進單一 HTML"""
    import base64
    here = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index("--python") + 1]))
    vendor = os.path.join(os.path.dirname(here), "web_app", "web", "vendor")
    nf = len(ob.data.polygons)
    mod = None
    if nf > target_faces:
        mod = ob.modifiers.new("分享用減面", "DECIMATE")
        mod.ratio = target_faces / nf
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tri)
    mat = np.empty(len(me.loop_triangles), np.int32)
    me.loop_triangles.foreach_get("material_index", mat)
    ev.to_mesh_clear()
    if mod:
        ob.modifiers.remove(mod)
    report_detail(f"【計算】分享網頁：{len(mat):,} 個三角形")
    b64 = lambda a: base64.b64encode(a.tobytes()).decode("ascii")
    data = {"pos": b64(co), "idx": b64(tri.astype(np.uint32)), "lab": b64(mat.astype(np.uint8)), "palette": _palette_hex(ob)}
    esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    with open(os.path.join(here, "share_template.html"), encoding="utf-8") as f:
        html = f.read()
    with open(os.path.join(vendor, "three.module.min.js"), "rb") as f:
        three = base64.b64encode(f.read()).decode("ascii")
    with open(os.path.join(vendor, "addons", "controls", "OrbitControls.js"), "rb") as f:
        orbit = base64.b64encode(f.read()).decode("ascii")
    html = (html.replace("{{TITLE}}", esc(title)).replace("{{META}}", esc(meta))
            .replace("{{THREE}}", three).replace("{{ORBIT}}", orbit).replace("{{DATA}}", json.dumps(data)))
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)


def export_model(ob, path):
    """只匯出分色模型 (含印材材質)。USDZ / GLB 的單位是公尺: 先縮成 1/1000 再匯出"""
    ext = os.path.splitext(path)[1].lower()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.hide_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if ext in (".usdz", ".usd", ".usdc", ".glb"):
        ob.scale = (0.001, 0.001, 0.001)
        bpy.context.view_layer.update()
    if ext in (".usdz", ".usd", ".usdc"):
        bpy.ops.wm.usd_export(filepath=path, selected_objects_only=True, export_materials=True)
    elif ext == ".glb":
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True)
    elif ext == ".fbx":
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_unit_scale=True)
    elif ext == ".obj":
        bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True, export_materials=True)
    else:
        fail(f"不支援的格式：{ext}")
    if not os.path.isfile(path):
        fail("Blender 沒有產生匯出檔")


def main():
    a = args()
    if not os.path.isfile(a.npz):
        fail("找不到這個模型的轉換快取，請先把這張概念圖轉成 3D")
    jobs = (a.out, a.render, a.video, a.angles, a.share, a.export)
    if not any(jobs):
        fail("沒有指定要做什麼 (--out / --render / --video / --angles / --share / --export)")
    n = 3 + sum(bool(x) for x in jobs)
    report_step(1, n, "建立分色模型")
    clear_scene()
    ams = build_ams(a.npz, a.name)
    smooth(ams)

    report_step(2, n, "匯入全彩 / 底座模型")
    extra = []
    if a.out:  # 只有存專案才需要另外兩份 (算圖、匯出只用分色模型)
        for path, suffix, label in ((a.full, "全彩", "全彩（頂點顏色）"), (a.base, "底座", "底座分色（頂點顏色）")):
            if path and os.path.isfile(path):
                ob = import_glb(path, f"{a.name}_{suffix}", label)
                if ob:
                    smooth(ob)
                    ob.hide_set(True)
                    ob.hide_render = True
                    extra.append(ob.name)

    report_step(3, n, "設定單位、燈光、相機與轉盤動畫")
    setup_scene(ams)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ams
    ams.select_set(True)

    i, result = 3, {"objects": [ams.name] + extra, "materials": len(ams.data.materials), "faces": len(ams.data.polygons)}
    for path in (a.out, a.render, a.video, a.share, a.export):
        if path:
            os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    if a.out:
        i += 1
        report_step(i, n, "存成 Blender 專案")
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=False)
        result["blend"] = os.path.abspath(a.out)
    if a.render:
        i += 1
        report_step(i, n, "拍 3D 模型照")
        render_still(os.path.abspath(a.render))
        result["render"] = os.path.abspath(a.render)
    if a.video:
        i += 1
        report_step(i, n, "拍 3D 模型 360° 影片")
        render_video(os.path.abspath(a.video))
        result["video"] = os.path.abspath(a.video)
    if a.angles:  # 會拿掉轉盤動畫: 放在存專案、影片之後
        i += 1
        report_step(i, n, "拍多角度 3D 模型照")
        result["angles"] = render_angles(os.path.abspath(a.angles))
    if a.share:
        i += 1
        report_step(i, n, "做互動 3D 分享網頁")
        write_share(ams, os.path.abspath(a.share), a.name, a.meta)
        result["share"] = os.path.abspath(a.share)
    if a.export:  # 會把模型縮成公尺: 放最後
        i += 1
        report_step(i, n, "匯出模型")
        export_model(ams, os.path.abspath(a.export))
        result["export"] = os.path.abspath(a.export)
    report_result(result)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # Blender --python 預設出錯也會結束碼 0, 這裡確定回報失敗
        import traceback
        traceback.print_exc()
        fail(f"Blender 處理失敗：{e}")
