#!/usr/bin/env python3
"""Evaluate a Regard skill version against the project corpus in tests/projects/.

Each project folder contains:
  build.py        Blender scene script (imports _lib.py copied next to it)
  commands.json   {"steps": [{"id", "tool": "shoot|export|contact", "args": [...], "expect_exit": 0}]}
  check.py        asserts on the produced files/logs and writes checks.json
  assets...       optional extra files copied as-is

    python3 tests/evaluate.py                          # score this checkout
    python3 tests/evaluate.py --json report.json      # save the full scorecard
    python3 tests/evaluate.py --baseline old.json     # diff against a previous run
    python3 tests/evaluate.py --only overhang,fit     # subset
    python3 tests/evaluate.py --list

Environment: BLENDER=/path/to/blender (default: see scripts/regard.py),
REGARD_PYTHON=python with Pillow/Playwright when python3 lacks them.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROJECTS = os.path.join(HERE, "projects")
CHECK_HELPER = os.path.join(PROJECTS, "_check.py")
LIB_HELPER = os.path.join(PROJECTS, "_lib.py")

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from regard import require_blender  # noqa: E402


def skill_version(skill_dir):
    path = os.path.join(skill_dir, "SKILL.md")
    try:
        with open(path, encoding="utf-8") as f:
            head = f.read(1200)
        m = re.search(r'version:\s*"([^"]+)"', head)
        return m.group(1) if m else "unknown"
    except OSError:
        return "missing"


def load_commands(proj_dir):
    with open(os.path.join(proj_dir, "commands.json"), encoding="utf-8") as f:
        return json.load(f).get("steps", [])


def run_step(step, work, skill, blender, python_bin, samples=0):
    tool = step["tool"]
    args = [str(a) for a in step.get("args", [])]
    launcher = os.path.join(skill, "scripts", "regard.py")
    if tool == "shoot" and samples:
        args += ["--samples", str(samples)]
    if tool in ("shoot", "export") and os.path.exists(launcher):
        cmd = [python_bin, launcher, tool]
        if step.get("blend"):
            cmd += ["--blend", step["blend"]]
        if not step.get("no_build"):
            cmd += ["--build", "build.py"]
        cmd += args
    elif tool == "shoot":  # versions up to 1.2.0 have no launcher
        cmd = [os.path.join(skill, "scripts", "shoot.sh")]
        if not step.get("no_build"):
            cmd += ["--build", "build.py"]
        cmd += args
    elif tool == "export":
        cmd = [blender, "-b"]
        if step.get("blend"):
            cmd += [step["blend"]]
        cmd += ["-P", os.path.join(skill, "scripts", "export.py"), "--"]
        if not step.get("no_build"):
            cmd += ["--build", "build.py"]
        cmd += args
    elif tool == "contact":
        cmd = [python_bin, os.path.join(skill, "scripts", "contact_sheet.py")] + args
    elif tool == "python":
        cmd = [python_bin] + args
    else:
        raise ValueError("unknown tool: %s" % tool)
    proc = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding="utf-8", errors="replace")
    log_path = os.path.join(work, "logs", step["id"] + ".log")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(" ".join(cmd) + "\n\n" + proc.stdout)
    expected = int(step.get("expect_exit", 0))
    return {"id": step["id"], "exit": proc.returncode, "expected": expected,
            "ok": proc.returncode == expected}


def run_project(name, skill, blender, python_bin, keep, samples=0):
    proj_dir = os.path.join(PROJECTS, name)
    work = tempfile.mkdtemp(prefix="regard-eval-%s-" % name)
    try:
        for entry in os.listdir(proj_dir):
            if entry in ("commands.json", "__pycache__"):
                continue
            src = os.path.join(proj_dir, entry)
            dst = os.path.join(work, entry)
            if os.path.isdir(src):
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
        shutil.copy2(CHECK_HELPER, os.path.join(work, "_check.py"))
        if os.path.exists(LIB_HELPER):
            shutil.copy2(LIB_HELPER, os.path.join(work, "_lib.py"))
        steps = []
        for step in load_commands(proj_dir):
            steps.append(run_step(step, work, skill, blender, python_bin, samples))
        checks = []
        check_script = os.path.join(proj_dir, "check.py")
        if os.path.exists(check_script):
            proc = subprocess.run([python_bin, "check.py"], cwd=work, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
            result_path = os.path.join(work, "checks.json")
            if os.path.exists(result_path):
                try:
                    with open(result_path, encoding="utf-8") as f:
                        checks = json.load(f)
                except ValueError as exc:
                    checks = [{"name": "check.py output", "ok": False,
                               "got": "invalid checks.json: %s" % exc, "expected": "valid JSON"}]
            else:
                checks = [{"name": "check.py ran", "ok": False, "got": proc.stdout[-400:],
                           "expected": "checks.json output"}]
        if keep:
            dest = os.path.join(os.path.abspath(keep), name)
            if os.path.isdir(dest):
                shutil.rmtree(dest)
            shutil.copytree(work, dest)
        ok = all(s["ok"] for s in steps) and bool(checks) and all(c["ok"] for c in checks)
        return {"ok": ok, "steps": steps, "checks": checks}
    finally:
        if not keep:
            shutil.rmtree(work, ignore_errors=True)


def print_scorecard(report, baseline=None):
    failed = []
    for name, result in sorted(report["projects"].items()):
        mark = "PASS" if result["ok"] else "FAIL"
        checks = result["checks"]
        passed = sum(1 for c in checks if c["ok"])
        print("%-4s %-22s %2d/%-2d checks" % (mark, name, passed, len(checks)))
        for s in result["steps"]:
            if not s["ok"]:
                print("     step %s: exit %s (expected %s)" % (s["id"], s["exit"], s["expected"]))
        for c in checks:
            if not c["ok"]:
                failed.append("%s/%s: got %r, expected %r" % (name, c["name"], c.get("got"), c.get("expected")))
                print("     FAIL %s: got %r, expected %r" % (c["name"], c.get("got"), c.get("expected")))
    print("\nRegard %s: %d/%d projects, %d/%d checks passed" % (
        report["version"], report["summary"]["projects_ok"], report["summary"]["projects"],
        report["summary"]["checks_ok"], report["summary"]["checks"]))
    if baseline:
        old = {}
        for pname, pres in baseline.get("projects", {}).items():
            for c in pres.get("checks", []):
                old[(pname, c["name"])] = c
        regressions, fixes, new = [], [], []
        now = {}
        for pname, pres in report["projects"].items():
            for c in pres.get("checks", []):
                now[(pname, c["name"])] = c
        for key, c in sorted(now.items()):
            if key not in old:
                new.append("%s/%s" % key)
            elif old[key]["ok"] and not c["ok"]:
                regressions.append("%s/%s: got %r (was %r)" % (key[0], key[1], c.get("got"), old[key].get("got")))
            elif not old[key]["ok"] and c["ok"]:
                fixes.append("%s/%s" % key)
        print("\nAgainst baseline (%s): %d regression(s), %d fixed, %d new check(s)" % (
            baseline.get("version", "?"), len(regressions), len(fixes), len(new)))
        for r in regressions:
            print("  REGRESSION", r)
        for f in fixes:
            print("  fixed     ", f)
        report["baseline_diff"] = {"regressions": regressions, "fixes": fixes, "new": new}
        return len(regressions)
    return 0


def write_markdown(report, path):
    lines = ["# Regard %s — evaluation" % report["version"], "",
             "%d/%d projects, %d/%d checks passed." % (
                 report["summary"]["projects_ok"], report["summary"]["projects"],
                 report["summary"]["checks_ok"], report["summary"]["checks"]), "",
             "| Project | Result | Checks | Failures |", "| --- | --- | ---: | --- |"]
    for name, result in sorted(report["projects"].items()):
        checks = result["checks"]
        ok = sum(1 for c in checks if c["ok"])
        fails = "; ".join(c["name"] for c in checks if not c["ok"])
        lines.append("| %s | %s | %d/%d | %s |" % (name, "PASS" if result["ok"] else "FAIL",
                                                ok, len(checks), fails or ""))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skill", default=ROOT, help="skill checkout to evaluate (default: this repo)")
    ap.add_argument("--projects", default=PROJECTS)
    ap.add_argument("--only", default="", help="comma separated project names")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--json", default="")
    ap.add_argument("--md", default="")
    ap.add_argument("--baseline", default="", help="previous report.json to diff against")
    ap.add_argument("--samples", type=int, default=0,
                    help="override render samples, e.g. 4 on a machine without a graphics card")
    ap.add_argument("--keep", default="", help="copy each work dir under this parent folder")
    args = ap.parse_args()
    sys.stdout.reconfigure(errors="replace")

    names = sorted(d for d in os.listdir(args.projects)
                   if os.path.isdir(os.path.join(args.projects, d)) and os.path.exists(os.path.join(args.projects, d, "commands.json")))
    if args.only:
        wanted = [n.strip() for n in args.only.split(",") if n.strip()]
        missing = [n for n in wanted if n not in names]
        if missing:
            raise SystemExit("unknown project(s): %s" % ", ".join(missing))
        names = [n for n in names if n in wanted]
    if args.list:
        for n in names:
            print(n)
        return 0

    skill = os.path.abspath(args.skill)
    blender = require_blender()
    python_bin = os.environ.get("REGARD_PYTHON") or sys.executable
    env_path = os.environ.get("PATH", "")
    if os.environ.get("REGARD_PYTHON"):
        os.environ["PATH"] = os.path.dirname(python_bin) + os.pathsep + env_path

    report = {"skill": skill, "version": skill_version(skill), "projects": {}}
    for name in names:
        report["projects"][name] = run_project(name, skill, blender, python_bin, args.keep, args.samples)
        print("[eval] %s %s" % (name, "ok" if report["projects"][name]["ok"] else "failed"), file=sys.stderr, flush=True)

    total = sum(len(r["checks"]) for r in report["projects"].values())
    ok = sum(sum(1 for c in r["checks"] if c["ok"]) for r in report["projects"].values())
    report["summary"] = {"projects": len(names),
                         "projects_ok": sum(1 for r in report["projects"].values() if r["ok"]),
                         "checks": total, "checks_ok": ok, "checks_failed": total - ok}

    baseline = None
    if args.baseline:
        with open(args.baseline, encoding="utf-8") as f:
            baseline = json.load(f)
    regressions = print_scorecard(report, baseline)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
    if args.md:
        write_markdown(report, args.md)
    all_ok = all(r["ok"] for r in report["projects"].values())  # failed steps count too
    return 0 if all_ok and not regressions else 1


if __name__ == "__main__":
    sys.exit(main())
