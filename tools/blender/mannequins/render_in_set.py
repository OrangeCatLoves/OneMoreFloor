"""Renders the style-test outfits in the Trivia set (Claude Code, 18 Dec 2026), headless in Blender.

    blender --background art-source/trivia/Trivia_Round01.blend --python tools/blender/mannequins/render_in_set.py -- \
        --suits Temp/suits --styles stunt,puffer,mascot --out Temp/suits

Loads each style's posed outfits (suit_<style>.blend, written by build_humans.py --stage suits --lineup) into the
Trivia theatre (never saved back), stands four players behind the podiums and in a row on the stage's apron, and
renders: the podium row from the audience, two players close up, the lineup in front of the stage, and a
third-person view from behind one player. Outputs set_<style>_<shot>.png under --out.
"""
import argparse
import math
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--suits", required=True, help="folder with suit_<style>.blend")
ap.add_argument("--styles", default="stunt,puffer,mascot")
ap.add_argument("--out", required=True)
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--width", type=int, default=1280)
ap.add_argument("--players", default="1,0,2,4", help="which built bodies (suit_index) stand at podiums 1-4")
ap.add_argument("--shots", default="podiums,close,third,lineup")
opt = ap.parse_args(argv)

PODIUM_X = [-4.8, -1.6, 1.6, 4.8]
STAGE_Z = 0.6
BEHIND_Y = -1.50           # behind the podiums (they face the audience, -y)
APRON_Y = -4.05            # in front of the podiums, on the stage's apron

scene = bpy.context.scene
scene.eevee.taa_render_samples = opt.samples
scene.render.resolution_x = opt.width
scene.render.resolution_y = round(opt.width * 9 / 16)
scene.render.image_settings.file_format = "PNG"


def camera(name, pos, target, lens):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    scene.collection.objects.link(cam)
    cam.location = Vector(pos)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    return cam


def load(style):
    path = os.path.join(opt.suits, f"suit_{style}.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = list(src.objects)
    groups = {}
    for ob in dst.objects:
        if ob is None or ob.type != "MESH":
            continue
        scene.collection.objects.link(ob)
        groups.setdefault(int(ob.get("suit_index", 0)), []).append(ob)
    return groups


def place(obs, x, y, turn=0.0):
    for ob in obs:
        ob.location = (x, y, STAGE_Z)
        ob.rotation_euler = (0.0, 0.0, math.radians(turn))


def width(obs):
    """A posed outfit's width across (x), arms included; objects are still at the origin, unrotated."""
    xs = [ob.matrix_world @ Vector(c) for ob in obs for c in ob.bound_box]
    return max(v.x for v in xs) - min(v.x for v in xs)


def render(cam, path):
    scene.camera = cam
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDERED", path, flush=True)


players = [int(p) for p in opt.players.split(",")]
cams = {
    "podiums": camera("CAM_Suits_Podiums", (0.0, -11.0, 2.9), (0.0, -2.0, 1.75), 27.0),
    "close": camera("CAM_Suits_Close", (1.2, -6.8, 2.55), (0.0, -1.6, 1.95), 38.0),
    "lineup": camera("CAM_Suits_Lineup", (0.0, -10.8, 1.55), (0.0, -3.9, 1.45), 42.0),
    "third": camera("CAM_Suits_Third", (2.15, 1.45, 3.05), (1.35, -4.6, 1.55), 30.0),
}
for style in [s for s in opt.styles.split(",") if s]:
    groups = load(style)
    shown = [groups[k] for k in players if k in groups]
    for obs in groups.values():
        for ob in obs:
            ob.hide_render = True
    for k, obs in enumerate(shown):
        place(obs, PODIUM_X[k], BEHIND_Y)
        for ob in obs:
            ob.hide_render = False
    for shot in ("podiums", "close", "third"):
        if shot in opt.shots:
            render(cams[shot], os.path.join(opt.out, f"set_{style}_{shot}.png"))
    for obs in groups.values():
        for ob in obs:
            ob.hide_render = False
    every = [groups[k] for k in sorted(groups)]
    order = [every[i] for i in (1, 3, 0, 2, 4) if i < len(every)] if len(every) == 5 else every
    # Side by side with a small gap (no touching hands), and the lens widened to fit the row.
    for obs in order:
        place(obs, 0.0, 0.0)
    ws = [width(obs) for obs in order]
    total = sum(ws) + 0.12 * (len(ws) - 1)
    x = -total / 2
    for k, (obs, w) in enumerate(zip(order, ws)):
        place(obs, x + w / 2, APRON_Y, turn=(k - (len(order) - 1) / 2) * -4.0)
        x += w + 0.12
    dist = abs(cams["lineup"].location.y - APRON_Y)
    cams["lineup"].data.lens = max(24.0, min(42.0, 18.0 * dist / (total / 2 + 0.35)))
    if "lineup" in opt.shots:
        render(cams["lineup"], os.path.join(opt.out, f"set_{style}_lineup.png"))
    for obs in groups.values():
        for ob in obs:
            bpy.data.objects.remove(ob)
