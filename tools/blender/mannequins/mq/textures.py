"""Procedural textures for the mannequins, as numpy RGBA arrays in [0, 1] (Claude Code, 10 Dec 2026)."""
import math

import numpy as np


def eye(size, iris, iris_r=0.235, pupil_r=0.092, seed=0):
    """An eyeball's front, for mq.head.eyeball's front-on UVs: a warm white, the iris with radial streaks and a dark
    rim, the pupil. `iris` is an RGB colour (linear)."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size]
    u = (x + 0.5) / size - 0.5
    v = (y + 0.5) / size - 0.5
    r = np.sqrt(u * u + v * v)
    a = np.arctan2(v, u)
    img = np.ones((size, size, 4))
    sclera = np.array([0.92, 0.90, 0.87])
    # The white darkens a little toward the edges (it curves away), with faint warm veins at the far edge.
    shade = 1.0 - 0.18 * np.clip((r - 0.30) / 0.2, 0, 1)
    img[..., :3] = sclera * shade[..., None]
    iris = np.asarray(iris)
    streak = 0.82 + 0.18 * np.sin(a * 37 + 1.7) * np.sin(a * 11 + 0.4) + 0.06 * rng.standard_normal(r.shape) * 0
    t = np.clip((r - pupil_r) / (iris_r - pupil_r), 0, 1)
    col = iris[None, None, :] * (0.62 + 0.55 * t * (1 - t) * 3.0)[..., None] * streak[..., None]
    col *= (1.0 - 0.55 * np.clip((r - (iris_r - 0.035)) / 0.035, 0, 1))[..., None]   # dark rim
    inside = r < iris_r
    img[inside, :3] = col[inside]
    # Soft edge between iris and white.
    edge = np.clip((r - iris_r) / 0.008, 0, 1)
    blend = (r >= iris_r) & (r < iris_r + 0.008)
    img[blend, :3] = (col[blend] * (1 - edge[blend, None]) + img[blend, :3] * edge[blend, None])
    img[r < pupil_r, :3] = np.array([0.015, 0.012, 0.012])
    return img


def save_png(img, path):
    """Write an RGBA array with Blender's image API (works headless)."""
    import bpy
    h, w = img.shape[:2]
    im = bpy.data.images.new("tmp_" + str(abs(hash(path)) % 10 ** 8), w, h, alpha=True)
    im.pixels.foreach_set(np.flipud(img).astype(np.float32).ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    return im
