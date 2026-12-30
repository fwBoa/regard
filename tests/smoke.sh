#!/usr/bin/env bash
# Regression smoke test for Regard.
#
#   tests/smoke.sh                         # run with default settings
#   tests/smoke.sh --json summary.json     # write the stable summary (for before/after diffs)
#   tests/smoke.sh --skill /path/to/regard # test another checkout
#
# Runs the public commands on a copy of assets/build-template.py in a temporary
# folder. Never writes into the skill. Set REGARD_PYTHON to a Python with
# Pillow/Playwright when python3 does not have them.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL="$(cd "$HERE/.." && pwd)"
JSON=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --skill) SKILL="$(cd "$2" && pwd)"; shift 2 ;;
    --json) JSON="$2"; shift 2 ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

if [[ -n "${REGARD_PYTHON:-}" ]]; then
  PATH="$(dirname "$REGARD_PYTHON"):$PATH"
  export PATH
fi

BLENDER_BIN="$(PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$HERE/../scripts" \
  python3 -c 'import regard; print(regard.require_blender())')"

WORK="$(mktemp -d "${TMPDIR:-/tmp}/regard-smoke.XXXXXX")"
cleanup() { rm -rf "$WORK"; }
trap cleanup EXIT

cp "$SKILL/assets/build-template.py" "$WORK/build.py"
cd "$WORK"

fail() { echo "FAIL: $*" >&2; exit 1; }

echo "[smoke] 1/10 default loop"
"$SKILL/scripts/shoot.sh" --build build.py --out renders --studio --ground > renders.log 2>&1 \
  || { cat renders.log; fail "shoot.sh default failed"; }

echo "[smoke] 2/10 six final views"
"$SKILL/scripts/shoot.sh" --build build.py --out renders_final --studio --ground \
  --views front,three_quarter,right,back,top,bottom --res 900 > final.log 2>&1 \
  || { cat final.log; fail "shoot.sh final views failed"; }

echo "[smoke] 3/10 export glb,stl,blend --mm"
"$BLENDER_BIN" -b -P "$SKILL/scripts/export.py" -- \
  --build build.py --out out/model --formats glb,stl,blend --mm > export.log 2>&1 \
  || { cat export.log; fail "export.py failed"; }

echo "[smoke] 4/10 broken STL is refused with code 2"
cat > broken.py <<'EOF'
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_plane_add(size=0.2)
EOF
set +e
"$BLENDER_BIN" -b -P "$SKILL/scripts/export.py" -- \
  --build broken.py --out out/broken --formats stl --mm > broken.log 2>&1
broken_code=$?
set -e
[[ "$broken_code" -eq 2 ]] || { cat broken.log; fail "broken STL exported with code $broken_code, expected 2"; }
[[ ! -f out/broken.stl ]] || fail "broken STL was delivered"

echo "[smoke] 5/10 section render"
"$SKILL/scripts/shoot.sh" --build build.py --out renders_section --studio --ground \
  --res 360 --views front,right --section Y:0 > section.log 2>&1 \
  || { cat section.log; fail "section render failed"; }

echo "[smoke] 6/10 advisory checks + guide"
"$BLENDER_BIN" -b -P "$SKILL/scripts/export.py" -- \
  --build build.py --out out/checked --formats glb,stl --mm \
  --overhang --bed 400x400x500 --overlap Body,Detail --overlap Detail,Missing \
  --guide --title "Smoke template" > checked.log 2>&1 \
  || { cat checked.log; fail "export with advisory checks failed"; }

echo "[smoke] 7/10 guide with declared assembly steps"
cp build.py guided.py
printf '\nTITLE = "Guided template"\nASSEMBLY = ["Fit the detail", "Glue both parts"]\n' >> guided.py
"$BLENDER_BIN" -b -P "$SKILL/scripts/export.py" -- \
  --build guided.py --out out/guided --formats glb --guide > guided.log 2>&1 \
  || { cat guided.log; fail "guided export without STL failed"; }

echo "[smoke] 8/10 photo-matching camera view"
"$SKILL/scripts/shoot.sh" --build build.py --out renders_camera --views "" --no-sheet \
  --res 240 --camera=-0.4,-0.4,0.35,0.0,0.0,0.18 > camera.log 2>&1 \
  || { cat camera.log; fail "camera view failed"; }

echo "[smoke] 9/10 rejected option is reported as such"
if "$SKILL/scripts/shoot.sh" --build build.py --out renders_typo --veiws front > typo.log 2>&1; then
  fail "a misspelled option was accepted"
fi
grep -q -- "unrecognized arguments: --veiws" typo.log || { cat typo.log; fail "misspelled option not named"; }
! grep -q "graphics card" typo.log || { cat typo.log; fail "misspelled option blamed on the graphics card"; }

echo "[smoke] 10/10 Three.js starter screenshot"
python3 -c 'import playwright' >/dev/null 2>&1 || echo "[smoke] playwright not available, screenshot skipped"
if python3 -c 'import playwright' >/dev/null 2>&1; then
  python3 "$SKILL/scripts/screenshot.py" "$SKILL/assets/web-starter" --views 4 --out shots > shots.log 2>&1 \
    || { cat shots.log; fail "screenshot.py failed"; }
fi

python3 - "$WORK" "$JSON" <<'EOF'
import json, os, sys

work, json_out = sys.argv[1], sys.argv[2]

def load(*p):
    with open(os.path.join(work, *p), encoding="utf-8") as f:
        return json.load(f)

m = load("renders", "manifest.json")
mf = load("renders_final", "manifest.json")
e = load("out", "model.export.json")
b = load("out", "broken.export.json")
ms = load("renders_section", "manifest.json")
mc = load("renders_camera", "manifest.json")
c = load("out", "checked.export.json")
g = load("out", "guided.export.json")

problems = []
def check(cond, msg):
    if not cond:
        problems.append(msg)

def files(man):
    return sorted(v["name"] for v in man["views"])

check(files(m) == ["back", "front", "right", "three_quarter", "top"], "default views: %s" % files(m))
check(files(mf) == ["back", "bottom", "front", "right", "three_quarter", "top"], "final views: %s" % files(mf))
check(m["orbit"] == 0 and mf["orbit"] == 0, "orbit should be 0 for stills")
check(all(os.path.exists(os.path.join(work, v["path"])) for v in m["views"]), "missing default render")
check(all(os.path.exists(os.path.join(work, v["path"])) for v in mf["views"]), "missing final render")
check(os.path.exists(os.path.join(work, "renders", "sheet.png")), "missing renders/sheet.png")
check(os.path.exists(os.path.join(work, "renders_final", "sheet.png")), "missing renders_final/sheet.png")
check(m["triangles"] > 0, "no triangles")
check(abs(m["size"][0] - 0.5) < 1e-4 and abs(m["size"][1] - 0.51) < 1e-4 and abs(m["size"][2] - 0.45) < 1e-4,
      "bbox size changed: %s" % m["size"])
check(not m["warnings"], "unexpected default warnings: %s" % m["warnings"])
check("section" not in m, "default manifest gained a section key")

check(e["print_ready"] is True, "template STL not print_ready: %s" % e["print_failures"])
check(sorted(os.path.basename(p) for p in e["files"]) == ["model.blend", "model.glb", "model.stl"],
      "export files: %s" % e["files"])
check(all(os.path.exists(p) for p in e["files"]), "missing export file")
check(len(e["print"]) == 2, "expected 2 template parts, got %d" % len(e["print"]))
check(all(r["closed"] and r["components"] == 1 for r in e["print"]), "template parts not solid")
check(e["stats"]["triangles"] == m["triangles"], "export triangles != render triangles")
check(not e["warnings"], "unexpected export warnings: %s" % e["warnings"])
check("checks" not in e and "guide" not in e, "default export gained check keys")

check(b["print_ready"] is False and b["print_failures"], "broken STL should fail preflight")
check(not b["files"], "broken STL delivered files: %s" % b["files"])

# Section: cap colour visible from the front, absent from the uncut right side.
warm = {}
try:
    from PIL import Image
    for side in ("front", "right"):
        im = Image.open(os.path.join(work, "renders_section", side + ".png")).convert("RGB")
        px = im.load()
        count = 0
        total = 0
        for y in range(0, im.height, 4):
            for x in range(0, im.width, 4):
                r, gr, bl = px[x, y]
                total += 1
                if r > 140 and r - bl > 50:
                    count += 1
        warm[side] = round(count / float(total), 3)
except ImportError:
    warm = None
check(ms.get("section") == {"axis": "Y", "offset": 0.0, "keep": "+"}, "section manifest: %s" % ms.get("section"))
check(os.path.exists(os.path.join(work, "renders_section", "sheet.png")), "missing section sheet")
check([v["name"] for v in mc["views"]] == ["camera"], "camera view name: %s" % mc["views"])
check(os.path.exists(os.path.join(work, "renders_camera", "camera.png")), "missing camera.png")
check(mc["views"] and len(mc["views"][0].get("camera", [])) == 3 and len(mc["views"][0].get("target", [])) == 3,
      "camera manifest entry missing coordinates")
if warm is not None:
    check(warm["front"] > 0.05, "section cap not visible from front: %s" % warm)
    check(warm["right"] < 0.01, "section cap leaked to the uncut side: %s" % warm)

# Advisory checks never change the exit code and never block delivery.
check(c["print_ready"] is True, "advisory checks blocked STL: %s" % c["print_failures"])
chk = c.get("checks", {})
over = {p["object"]: p for p in chk.get("overhang", {}).get("parts", [])}
check(set(over) == {"Body", "Detail"}, "overhang parts: %s" % sorted(over))
check(all(p["overhang_ratio"] > 0 for p in over.values()), "overhang ratio should be positive")
check(chk.get("bed", {}).get("fits") is False, "bed check should fail for the 500 mm body")
bed_parts = {p["object"]: p for p in chk.get("bed", {}).get("parts", [])}
check(bed_parts["Body"]["over_mm"] == [100.0, 100.0, 0.0], "bed over: %s" % bed_parts["Body"]["over_mm"])
check(bed_parts["Detail"]["fits"] is True, "detail should fit the bed")
ov = chk.get("overlap", [])
check(len(ov) == 2, "overlap results: %s" % ov)
check(ov and ov[0].get("interfering") is True and 158.0 < ov[0].get("overlap_cm3", 0) < 164.0,
      "expected ~160.7 cm3 interference: %s" % (ov[:1]))
check(len(ov) == 2 and ov[1].get("evaluated") is False, "missing part should not be evaluated")
guide_path = os.path.join(work, "out", "checked.md")
check(os.path.exists(guide_path), "missing checked.md")
guide_text = open(guide_path, encoding="utf-8").read() if os.path.exists(guide_path) else ""
check(guide_text.startswith("# Smoke template"), "guide title missing")
check("| Body | 500 × 500 × 450 |" in guide_text, "guide parts row missing")
check("interfere" in guide_text and "not evaluated" in guide_text, "guide overlap rows missing")
check("No assembly steps declared" in guide_text, "guide assembly placeholder missing")
check(os.path.basename(c.get("guide", "")) == "checked.md", "export.json guide path: %s" % c.get("guide"))

guided_text = open(os.path.join(work, "out", "guided.md"), encoding="utf-8").read() \
    if os.path.exists(os.path.join(work, "out", "guided.md")) else ""
check(guided_text.startswith("# Guided template"), "guided title missing")
check("1. Fit the detail" in guided_text and "2. Glue both parts" in guided_text, "assembly steps missing")
check(g["print_ready"] is None and "## Parts" in guided_text, "guide without STL should still list parts")

shot_names = []
shots_dir = os.path.join(work, "shots")
if os.path.isdir(shots_dir):
    shot_names = sorted(f for f in os.listdir(shots_dir) if f.endswith(".png"))

summary = {
    "default_views": files(m),
    "default_bbox_size": m["size"],
    "default_triangles": m["triangles"],
    "default_warnings": m["warnings"],
    "final_views": files(mf),
    "export_files": sorted(os.path.basename(p) for p in e["files"]),
    "export_print_ready": e["print_ready"],
    "export_stats": e["stats"],
    "export_warnings": e["warnings"],
    "export_parts": [{k: r[k] for k in ("object", "volume_cm3", "mass_pla_g", "bbox_mm",
                                        "fill_ratio", "triangles", "closed", "components")}
                     for r in e["print"]],
    "broken_code": 2,
    "broken_print_ready": b["print_ready"],
    "broken_file_count": len(b["files"]),
    "section_warm": warm,
    "checked": {
        "print_ready": c["print_ready"],
        "overhang": chk.get("overhang", {}).get("parts"),
        "bed": chk.get("bed"),
        "overlap": chk.get("overlap"),
    },
    "shots": shot_names,
    "problems": problems,
}
if json_out:
    with open(json_out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
print(json.dumps(summary, indent=2))
if problems:
    for p in problems:
        print("FAIL:", p, file=sys.stderr)
    sys.exit(1)
print("[smoke] all checks passed")
EOF
