#!/usr/bin/env python3
"""Run Regard on macOS, Windows or Linux. Finds Blender, then builds, renders or exports.

    python3 regard.py shoot --build build.py --out renders --studio --ground
    python3 regard.py shoot --blend model.blend --out renders --views front,right
    python3 regard.py export --build build.py --out out/model --formats glb,blend
    python3 regard.py doctor

`shoot` renders the fixed views and stitches the contact sheet; its options go to
render_views.py. `export` forwards its options to export.py. `doctor` lists what
was found on this machine. On Windows, type `python` or `py` instead of `python3`.

Set BLENDER to the Blender executable when it lives in an unusual place, and
REGARD_PYTHON to a Python with Pillow when this one lacks it.
"""

import glob
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _executable(path):
    return os.path.isfile(path) and os.access(path, os.X_OK)


def _newest_first(paths):
    """Blender 5.10 before 5.9: compare version numbers, not text."""
    return sorted(paths, key=lambda p: [int(n) for n in re.findall(r"\d+", p)], reverse=True)


def _install_paths():
    """Usual install locations for this system, best candidate first."""
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        return [os.path.join(root, "Blender.app/Contents/MacOS/Blender")
                for root in ("/Applications", os.path.join(home, "Applications"))]
    if os.name == "nt":
        found = []
        for var in ("ProgramFiles", "ProgramW6432", "LOCALAPPDATA"):
            root = os.environ.get(var)
            if root:
                sub = "Programs" if var == "LOCALAPPDATA" else ""
                found += _newest_first(glob.glob(os.path.join(
                    glob.escape(root), sub, "Blender Foundation", "Blender*", "blender.exe")))
        steam = os.environ.get("ProgramFiles(x86)")
        if steam:
            found.append(os.path.join(steam, "Steam", "steamapps", "common", "Blender", "blender.exe"))
        return found
    found = []
    for root in ("/opt", home, os.path.join(home, "Applications"), os.path.join(home, ".local", "opt")):
        found += _newest_first(glob.glob(os.path.join(glob.escape(root), "blender*", "blender")))
    return found + [
        "/snap/bin/blender",
        os.path.join(home, ".local/share/Steam/steamapps/common/Blender/blender"),
        os.path.join(home, ".local/share/flatpak/exports/bin/org.blender.Blender"),
        "/var/lib/flatpak/exports/bin/org.blender.Blender",
    ]


def find_blender():
    """Path of the Blender executable, or None. BLENDER wins over everything else."""
    env = os.environ.get("BLENDER", "").strip().strip('"')
    if env:
        path = shutil.which(os.path.expanduser(env))
        if path:
            return path
        print("[regard] BLENDER=%s is not an executable file; searching elsewhere." % env,
              file=sys.stderr)
    installed = [p for p in _install_paths() if _executable(p)]
    on_path = shutil.which("blender")
    if sys.platform == "darwin":
        return installed[0] if installed else on_path
    return on_path or (installed[0] if installed else None)


def require_blender():
    blender = find_blender()
    if not blender:
        example = {"darwin": "/Applications/Blender.app/Contents/MacOS/Blender",
                   "win32": r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"}
        sys.exit("Blender not found. Install it from https://www.blender.org/download/ or set "
                 "BLENDER to its executable, e.g. %s" % example.get(sys.platform, "/opt/blender/blender"))
    return blender


def python_with_pillow():
    return os.environ.get("REGARD_PYTHON") or sys.executable


def take(args, name):
    """Remove `name VALUE` or `name=VALUE` from args; return (value or None, remaining args)."""
    value, rest, i = None, [], 0
    while i < len(args):
        if args[i] == name:
            if i + 1 >= len(args):
                sys.exit("%s needs a value" % name)
            value = args[i + 1]
            i += 2
        elif args[i].startswith(name + "="):
            value = args[i][len(name) + 1:]
            i += 1
        else:
            rest.append(args[i])
            i += 1
    return value, rest


def run(cmd):
    sys.stdout.flush()
    return subprocess.run(cmd).returncode


def shoot(args):
    blender = require_blender()
    blend, args = take(args, "--blend")
    out, args = take(args, "--out")
    out = out or "renders"
    args += ["--out", out]
    cmd = [blender, "-b"]
    if blend:
        cmd.append(blend)
    else:
        cmd.append("--factory-startup")
        args.append("--fresh")
    print("[shoot] %s" % blender)
    code = run(cmd + ["--python-exit-code", "1", "-P", os.path.join(HERE, "render_views.py"), "--"] + args)
    if code:
        # A Python error exits with 1 and a rejected option with 2. Any other code means Blender
        # itself stopped, often without a word: EEVEE does that when it finds no graphics card.
        if code not in (1, 2) and "CYCLES" not in args and "--engine=CYCLES" not in args:
            print("[shoot] Blender stopped during the render (code %d). EEVEE needs a graphics card "
                  "with a recent driver; retry with --engine CYCLES, which runs on the processor."
                  % code, file=sys.stderr)
        return 1

    manifest = os.path.join(out, "manifest.json")
    if "--no-sheet" in args or not os.path.isfile(manifest):
        return 0
    with open(manifest, encoding="utf-8") as f:
        orbit = json.load(f)["orbit"]
    if orbit <= 0:
        return run([python_with_pillow(), os.path.join(HERE, "contact_sheet.py"), out])
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("[shoot] FFmpeg not found. Frames are available in %s." % os.path.join(out, "frames"),
              file=sys.stderr)
        return 0
    video = os.path.join(out, "orbit.mp4")
    code = run([ffmpeg, "-y", "-loglevel", "error", "-framerate", "24",
                "-i", os.path.join(out, "frames", "frame_%03d.png"), "-frames:v", str(orbit),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart", video])
    if not code:
        print("[shoot] video: %s" % video)
    return code


def export(args):
    blender = require_blender()
    blend, args = take(args, "--blend")
    cmd = [blender, "-b"] + ([blend] if blend else [])
    code = run(cmd + ["--python-exit-code", "1", "-P", os.path.join(HERE, "export.py"), "--"] + args)
    return code if 0 <= code < 256 else 1


def doctor(args):
    def first_line(cmd):
        try:
            out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 encoding="utf-8", errors="replace", timeout=120).stdout
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return out.strip().splitlines()[0] if out.strip() else ""

    blender = find_blender()
    python = python_with_pillow()

    def module(name):
        return subprocess.run([python, "-c", "import " + name], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode == 0

    install = "missing: %s -m pip install " % python
    print("blender     %s" % ("%s (%s)" % (blender, first_line([blender, "--version"]) or "does not start")
                              if blender else "missing: install it or set BLENDER"))
    print("python      %s" % python)
    print("pillow      %s" % ("ok" if module("PIL.Image") else install + "pillow  (contact sheets)"))
    print("playwright  %s" % ("ok" if module("playwright.sync_api") else install + "playwright  (web captures only)"))
    print("ffmpeg      %s" % (shutil.which("ffmpeg") or "missing  (turntable video only)"))
    return 0 if blender else 1


COMMANDS = {"shoot": shoot, "export": export, "doctor": doctor}


def main():
    # A path or object name outside the console's code page must not stop the run (Windows).
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    command = COMMANDS.get(sys.argv[1])
    if not command:
        print("unknown command: %s (expected %s)" % (sys.argv[1], ", ".join(COMMANDS)), file=sys.stderr)
        return 2
    return command(sys.argv[2:])


if __name__ == "__main__":
    sys.exit(main())
