"""Load the generated geometry into Blender's engine. Runs in .venv-blender."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from materials import PLAIN
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
TEX = ROOT / "build/textures"
SUN_TO_SKY = 4.6                    # direct sun (facing it) over skylight on the ground, clear spring afternoon

def material(name: str, tiles: dict):
    m = bpy.data.materials.new(name)
    nt = m.node_tree if m.node_tree else (setattr(m, "use_nodes", True) or m.node_tree)
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    if name in tiles:
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "tile"
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / tiles[name][0], 1 / tiles[name][1], 1)
        nt.links.new(uv.outputs[0], mp.inputs[0])
        for tag, sock in (("diff", "Base Color"), ("rough", "Roughness"), ("nor", None)):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(str(TEX / f"{name}_{tag}.jpg"), check_existing=True)
            t.image.colorspace_settings.name = "sRGB" if tag == "diff" else "Non-Color"
            nt.links.new(mp.outputs[0], t.inputs[0])
            if sock:
                nt.links.new(t.outputs[0], b.inputs[sock])
            else:
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nm.uv_map = "tile"
                nt.links.new(t.outputs[0], nm.inputs["Color"])
                nt.links.new(nm.outputs[0], b.inputs["Normal"])
    else:
        c, r, k = PLAIN[name]
        b.inputs["Base Color"].default_value = (*c, 1)
        b.inputs["Roughness"].default_value = r
        b.inputs["Metallic"].default_value = k
    return m


def load(names=("call", "street")) -> list:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tiles = json.loads((TEX / "tiles.json").read_text())
    mats, obs = {}, []
    for f in names:
        d = np.load(ROOT / f"build/scene/{f}.npz")
        for key in sorted({k.rsplit("|", 1)[0] for k in d.files}, key=lambda k: int(k.split("|")[0])):
            _, mat, part = key.split("|")
            v, n, uv, t = (d[f"{key}|{q}"] for q in ("v", "n", "uv", "t"))
            me = bpy.data.meshes.new(f"{f}|{mat}|{part}")
            me.vertices.add(len(v))
            me.vertices.foreach_set("co", v.ravel())
            me.loops.add(t.size)
            me.loops.foreach_set("vertex_index", t.ravel())
            me.polygons.add(len(t))
            me.polygons.foreach_set("loop_start", np.arange(0, t.size, 3, dtype=np.int32))
            me.update(calc_edges=True)
            u = me.uv_layers.new(name="tile")
            u.data.foreach_set("uv", uv[t.ravel()].ravel())
            me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
            me.normals_split_custom_set_from_vertices(n.tolist())
            if mat not in mats:
                mats[mat] = material(mat, tiles)
            me.materials.append(mats[mat])
            o = bpy.data.objects.new(me.name, me)
            o["part"], o["mat"], o["set"] = part, mat, f
            bpy.context.scene.collection.objects.link(o)
            obs.append(o)
    return obs


def lighting(sun=True) -> None:
    sc, sky = bpy.context.scene, json.loads((TEX / "sky.json").read_text())
    w = bpy.data.worlds.new("sky")
    sc.world = w
    nt = w.node_tree if w.node_tree else (setattr(w, "use_nodes", True) or w.node_tree)
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    e = nt.nodes.new("ShaderNodeTexEnvironment")
    e.image = bpy.data.images.load(str(TEX / "sky_light.hdr"))
    nt.links.new(e.outputs[0], bg.inputs[0])
    if sun:
        l = bpy.data.lights.new("sun", "SUN")
        l.energy = SUN_TO_SKY * sky["sky_irradiance"]
        l.color, l.angle = (1.0, .93, .82), .0093
        o = bpy.data.objects.new("sun", l)
        o.rotation_euler = Vector(sky["sun"]).to_track_quat("Z", "Y").to_euler()
        sc.collection.objects.link(o)


def cycles(samples: int) -> None:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "METAL"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "METAL"
    sc.cycles.device, sc.cycles.samples = "GPU", samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces = 6, 4
    sc.view_settings.view_transform = "AgX"


def camera(c: dict, width: int):
    """Set the picture up as a historical camera: same place, direction, lens and off-centre framing."""
    sc = bpy.context.scene
    W, H = c["size"]
    M = max(W, H)
    cd = bpy.data.cameras.new(c["name"])
    cd.sensor_fit, cd.sensor_width, cd.lens = "AUTO", 36, c["focal"] / M * 36
    cd.shift_x, cd.shift_y = (W / 2 - c["pp"][0]) / M, (c["pp"][1] - H / 2) / M
    cd.clip_end, cd.clip_start = 2000, .05
    o = bpy.data.objects.new(c["name"], cd)
    R = np.array(c["R"]).T @ np.diag([1, -1, -1])
    o.matrix_world = Matrix.Translation(c["centre"]) @ Matrix(R.tolist()).to_4x4()
    sc.collection.objects.link(o)
    sc.camera = o
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = width, round(width * H / W), 100
    return o


def render(path, exposure: float) -> None:
    sc = bpy.context.scene
    sc.view_settings.exposure = exposure
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def args() -> list[str]:
    return sys.argv[1:]
