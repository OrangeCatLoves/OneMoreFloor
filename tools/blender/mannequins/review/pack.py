"""Packs the review export (Temp/mannequins/review: .gltf + .bin + textures/) into one binary glTF per model with the
textures inside, stored as base64 text (<name>.glb.txt), the form the private review page can be published in.
Usage: python tools/blender/mannequins/review/pack.py Temp/mannequins/review Temp/mannequins/review-pack
"""
import base64
import json
import os
import shutil
import struct
import sys


def pack(src_dir, name, out_dir):
    g = json.load(open(os.path.join(src_dir, name + ".gltf"), encoding="utf8"))
    blob = bytearray(open(os.path.join(src_dir, g["buffers"][0]["uri"]), "rb").read())
    for img in g.get("images", []):
        data = open(os.path.join(src_dir, img.pop("uri")), "rb").read()
        while len(blob) % 4:
            blob.append(0)
        g["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
        blob += data
        img["bufferView"] = len(g["bufferViews"]) - 1
        img["mimeType"] = "image/png"
    while len(blob) % 4:
        blob.append(0)
    g["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(g, separators=(",", ":")).encode("utf8")
    js += b" " * (-len(js) % 4)
    glb = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob))
    glb += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob)
    with open(os.path.join(out_dir, name + ".glb.txt"), "w", encoding="ascii") as fh:
        fh.write(base64.b64encode(glb).decode("ascii"))
    return len(glb)


def main(src_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for f in sorted(os.listdir(src_dir)):
        if f.endswith(".gltf"):
            print(f[:-5], pack(src_dir, f[:-5], out_dir), "bytes")
    shutil.copy(os.path.join(src_dir, "data.json"), out_dir)
    shutil.copy(os.path.join(os.path.dirname(__file__), "index.html"), out_dir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
