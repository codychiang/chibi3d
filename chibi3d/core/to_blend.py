"""
to_blend — 把 Chibi3D 的 3D 作品存成 Blender 專案 (.blend)。在 Blender 裡執行 (不是 venv):

    blender.exe --background --factory-startup --python to_blend.py -- \
        --npz <name_key>_mesh.npz --full <name_key>_full.glb [--base <底座 ams.glb>] --name 作品名 --out 作品.blend

.blend 裡面:
  - 「<作品名>_分色」: 完整解析度網格 (npz), 每種印材一個材質 (印材1 #RRGGBB …), 每個三角形照分色結果指定材質
    -> 在 Blender 改材質顏色就是改印材顏色
  - 「<作品名>_全彩」: 預覽用的全彩模型 (頂點顏色, 已減面), 預設隱藏
  - 「<作品名>_底座」: 有加底座 / 掛環時才有, 分色預覽 (已減面), 預設隱藏
單位是 mm (1 Blender 單位 = 1 mm), Z 朝上, 底部在 z = 0 附近。另外放一盞燈、一台對準模型的相機。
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
    ap.add_argument("--out", required=True)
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


def setup_scene(target):
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.length_unit = "MILLIMETERS"
    sc.unit_settings.scale_length = 0.001  # 1 Blender 單位 = 1 mm
    lo, hi = bounds([target])
    c = (lo + hi) / 2
    size = max((hi - lo).length, 1.0)

    cam = bpy.data.objects.new("相機", bpy.data.cameras.new("相機"))
    cam.data.lens = 50
    cam.data.clip_start = size * 0.01
    cam.data.clip_end = size * 100
    sc.collection.objects.link(cam)
    cam.location = c + Vector((0.0, -1.0, 0.35)).normalized() * size * 2.0
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam

    light = bpy.data.objects.new("燈光", bpy.data.lights.new("燈光", "SUN"))
    light.data.energy = 3.0
    light.rotation_euler = (math.radians(50), 0, math.radians(30))
    sc.collection.objects.link(light)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("World")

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


def main():
    a = args()
    if not os.path.isfile(a.npz):
        fail("找不到這個模型的轉換快取，請先把這張概念圖轉成 3D")
    n = 4
    report_step(1, n, "建立分色模型")
    clear_scene()
    ams = build_ams(a.npz, a.name)

    report_step(2, n, "匯入全彩 / 底座模型")
    extra = []
    for path, suffix, label in ((a.full, "全彩", "全彩（頂點顏色）"), (a.base, "底座", "底座分色（頂點顏色）")):
        if path and os.path.isfile(path):
            ob = import_glb(path, f"{a.name}_{suffix}", label)
            if ob:
                ob.hide_set(True)
                ob.hide_render = True
                extra.append(ob.name)

    report_step(3, n, "設定單位、相機與燈光")
    setup_scene(ams)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ams
    ams.select_set(True)

    report_step(4, n, "存成 Blender 專案")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out), compress=False)
    report_result({"blend": os.path.abspath(a.out), "objects": [ams.name] + extra,
                   "materials": len(ams.data.materials), "faces": len(ams.data.polygons)})


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # Blender --python 預設出錯也會結束碼 0, 這裡確定回報失敗
        import traceback
        traceback.print_exc()
        fail(f"轉成 Blender 專案失敗：{e}")
