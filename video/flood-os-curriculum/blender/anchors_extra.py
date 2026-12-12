"""Screen positions of label points (no render). Writes assets/renders/anchors_extra.json."""
import json, os, sys
sys.argv = sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import scenes as S

POINTS = {
    "s05_filter": {f"R{i+1}": (0, -r, z) for i, (r, z) in enumerate([(2.4, 3.9), (1.9, 3.0), (1.4, 2.1), (0.9, 1.2)])},
    "s06_workflow": {f"N{i+1}": (x, y, 1.15) for i, (x, y) in enumerate([(-4.2, 1.8), (-2.1, 0.6), (0, 0), (2.1, -0.6), (4.2, -1.8)])},
    "s07_skill": dict({f"B{i+1}": None for i in range(6)}, C=(0, 0, 2.3)),
    "s09_steps": {f"S{i+1}": (i * 1.6 - 2.4, -1.1, 0.5 + i * 0.6) for i in range(4)},
    "s10_outcomes": {f"P{i+1}": (x, -0.8, 0.05) for i, x in enumerate([-3.3, -1.1, 1.1, 3.3])},
    "s03_stack": {f"L{i+1}": (-1.5, -1.0, 0.3 + i * 1.05) for i in range(5)},
}
out = {}
for name, pts in POINTS.items():
    S.reset()
    getattr(S, name)(S.materials())
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    res = {}
    for k, p in pts.items():
        w = bpy.data.objects[k].matrix_world.translation if p is None else Vector(p)
        v = world_to_camera_view(sc, sc.camera, w)
        res[k] = [round(v.x * 1920), round((1 - v.y) * 1080)]
    out[name] = res
dst = os.environ.get("OUTDIR") or os.path.join(HERE, "..", "assets", "renders")
os.makedirs(dst, exist_ok=True)
json.dump(out, open(os.path.join(dst, "anchors_extra.json"), "w"), indent=1)
print(json.dumps(out))
