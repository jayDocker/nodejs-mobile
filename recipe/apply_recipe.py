#!/usr/bin/env python3
"""Apply the nodejs-mobile recipe to an extracted pristine Node tree.

Usage: python3 recipe/apply_recipe.py <tree>

Steps: normalize the covered text files (CRLF -> LF), apply mobile.patch with
`git apply`, drop in blob sidecars, then verify every manifest entry.
Exits non-zero on any mismatch so prepare.sh can gate on it.
"""

import hashlib
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "manifest.tsv")
PATCH = os.path.join(HERE, "mobile.patch")
BLOBS = os.path.join(HERE, "blob")


def strip_eol(data):
    return data.replace(b"\r\n", b"\n")


def entries():
    for line in open(MANIFEST, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line:
            continue
        kind, mode, digest, path = line.split("\t")
        yield kind, mode, digest, path


def main():
    if len(sys.argv) != 2:
        print("usage: apply_recipe.py <tree>", file=sys.stderr)
        return 2
    tree = os.path.abspath(sys.argv[1])
    if not os.path.isdir(tree):
        print(f"not a directory: {tree}", file=sys.stderr)
        return 2

    # Normalize text files that already exist so patch context matches.
    for kind, _, _, rel in entries():
        if kind != "file":
            continue
        full = os.path.join(tree, rel)
        if os.path.isfile(full):
            data = open(full, "rb").read()
            norm = strip_eol(data)
            if norm != data:
                open(full, "wb").write(norm)

    if not os.path.isdir(os.path.join(tree, ".git")):
        subprocess.run(["git", "init", "-q"], cwd=tree, check=True)
    applied = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "apply", "-p2", "--binary", PATCH],
        cwd=tree, capture_output=True,
    )
    if applied.returncode != 0:
        sys.stderr.write(applied.stderr.decode("utf-8", "replace"))
        return 1

    for kind, mode, _, rel in entries():
        if kind != "blob":
            continue
        src = os.path.join(BLOBS, rel)
        dst = os.path.join(tree, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)

    for kind, _, _, rel in entries():
        if kind != "deleted":
            continue
        full = os.path.join(tree, rel)
        if os.path.isfile(full):
            os.remove(full)

    failed = []
    for kind, mode, digest, rel in entries():
        full = os.path.join(tree, rel)
        if kind == "deleted":
            if os.path.exists(full):
                failed.append(f"expected deleted: {rel}")
            continue
        if not os.path.isfile(full):
            failed.append(f"missing: {rel}")
            continue
        data = open(full, "rb").read()
        actual = hashlib.sha256(strip_eol(data) if kind == "file" else data).hexdigest()
        if actual != digest:
            failed.append(f"hash mismatch: {rel}")
            continue
        want_exec = mode == "755"
        if bool(os.stat(full).st_mode & 0o111) != want_exec:
            os.chmod(full, 0o755 if want_exec else 0o644)

    if failed:
        for line in failed:
            print(line, file=sys.stderr)
        return 1
    print(f"recipe applied and verified ({sum(1 for _ in entries())} entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
