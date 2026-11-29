"""Render a few test frames from scene.blend for a quick inspection.

Not part of the final pipeline. Use from the production folder:
    cd production/<slug>
    blender -b 02-blender/scene.blend --python ../../scripts/preview_frames.py
"""
import os
import bpy

FRAMES = [int(x) for x in os.environ.get(
    "PREVIEW_FRAMES", "1,170,360,720,1060,1400,1650"
).split(",")]
OUT = os.environ.get("PREVIEW_DIR", "/tmp/opencode/preview")
SCALE = float(os.environ.get("PREVIEW_SCALE", "0.5"))
SAMPLES = int(os.environ.get("PREVIEW_SAMPLES", "8"))

os.makedirs(OUT, exist_ok=True)

scene = bpy.context.scene
scene.render.resolution_x = int(1080 * SCALE)
scene.render.resolution_y = int(1920 * SCALE)
scene.eevee.taa_render_samples = SAMPLES

for f in FRAMES:
    scene.frame_set(f)
    scene.render.filepath = os.path.join(OUT, f"f_{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print(f"[OK] frame {f} -> {scene.render.filepath}")
