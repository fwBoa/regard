import json
import os
import struct
import _check as C

m = C.load("renders", "manifest.json")
e = C.load("out", "sign.export.json")
C.check("render clean for image material", not any("ImageMat" in w for w in m["warnings"]), m["warnings"])
C.check("export warns only procedural material", len(e["warnings"]) == 1 and "ProceduralMat: Roughness is linked" in e["warnings"][0] and "ImageMat" not in e["warnings"][0], e["warnings"])
path = os.path.join("out", "sign.glb")
C.check("glb written", os.path.exists(path), e["files"])
if os.path.exists(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, version, length = struct.unpack("<4sII", data[:12])
    clen, ctype = struct.unpack("<I4s", data[12:20])
    gltf = json.loads(data[20:20 + clen].decode("utf-8"))
    images = gltf.get("images", [])
    mats = gltf.get("materials", [])
    tex_mats = [mt for mt in mats if mt.get("pbrMetallicRoughness", {}).get("baseColorTexture")]
    C.check("glb embeds the sign texture", magic == b"glTF" and len(images) >= 1 and len(tex_mats) >= 1, (len(images), len(tex_mats)))
C.check("no floating part", m["contact"]["floating"] == [], m["contact"])
guide = C.text("out", "sign.md")
C.check("guide lists parts", "| ImagePanel |" in guide and "| Backboard |" in guide and "| ProceduralTrim |" in guide, "rows")
C.check("guide columns Solid and STL", "| Solid | STL |" in guide and guide.count("| yes | yes |") == 6, guide.count("| yes | yes |"))
C.finish()
