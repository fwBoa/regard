"""Tiny assertion helper imported by each project's check.py."""
import json
import os
import sys

CHECKS = []


def check(name, ok, got=None, expected=None):
    CHECKS.append({"name": name, "ok": bool(ok), "got": got, "expected": expected})


def close(a, b, tol):
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return False


def load(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return json.load(f)


def text(*parts):
    with open(os.path.join(*parts), encoding="utf-8", errors="replace") as f:
        return f.read()


def finish():
    with open("checks.json", "w", encoding="utf-8") as f:
        json.dump(CHECKS, f, indent=2)
    print(json.dumps({"passed": sum(1 for c in CHECKS if c["ok"]), "total": len(CHECKS)}))
    sys.exit(0 if all(c["ok"] for c in CHECKS) else 1)
