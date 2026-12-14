#!/usr/bin/env python3
"""Generate the nodejs-mobile recipe from a pristine Node release tree and the
current checkout.

Outputs (all inside --out):
  upstream-base.txt   pinned release tarball name, url and sha256
  mobile.patch        unified diff (a/ b/ prefixes) over normalized text files
  blob/<path>         raw copies for files whose changes cannot live in a
                      unified diff (binary content)
  manifest.tsv        TYPE \t MODE \t SHA256 \t PATH
                      TYPE is file (text, compared after CRLF->LF), blob (raw
                      bytes) or deleted (path must be absent afterwards)
  changed-paths.txt   the candidate path list (documentation)

Only changed paths plus the mobile-only allowlist are considered; untouched
upstream files are out of scope by construction.
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys

MOBILE_ALLOW = [
    "README.md",
    "android-configure",
    "android-patches",
    "doc_mobile",
    "src/node_mobile_version.h",
    "test/parallel/test-mobile-worker-env-clone.js",
    ".github/workflows/build-mobile.yml",
    ".github/workflows/ios-framework.yml",
    ".github/workflows/smoke-android.yml",
    "tools/android_build.sh",
    "tools/copy_libnode_headers.sh",
    "tools/fix_host_arch.py",
    "tools/ios_framework_prepare.sh",
    "tools/ios-framework",
    "tools/mobile-test",
]


def strip_eol(data):
    return data.replace(b"\r\n", b"\n")


def is_binary(data):
    return b"\x00" in data[:8192]


def read(path):
    return open(path, "rb").read()


def walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in filenames:
            full = os.path.join(dirpath, name)
            yield os.path.relpath(full, root).replace(os.sep, "/"), full


def under_allow(rel):
    return any(rel == p or rel.startswith(p.rstrip("/") + "/") for p in MOBILE_ALLOW)


def same(base_data, ours_data):
    if base_data == ours_data:
        return True
    return strip_eol(base_data) == strip_eol(ours_data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--ours", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tarball", required=True)
    args = ap.parse_args()

    base = dict(walk(args.base))
    ours = dict(walk(args.ours))

    text_changed = []
    blob_changed = []
    deleted = []

    for rel in sorted(set(base) | set(ours)):
        if rel not in base:
            if under_allow(rel):
                data = read(ours[rel])
                (blob_changed if is_binary(data) else text_changed).append(rel)
            continue
        if rel not in ours:
            deleted.append(rel)
            continue
        bdata = read(base[rel])
        odata = read(ours[rel])
        if same(bdata, odata):
            continue
        (blob_changed if is_binary(odata) else text_changed).append(rel)

    os.makedirs(args.out, exist_ok=True)
    gen = os.path.join(args.out, ".gen")
    shutil.rmtree(gen, ignore_errors=True)
    for side, root, rels in (("a", args.base, text_changed), ("b", args.ours, text_changed)):
        for rel in rels:
            src = os.path.join(root, rel)
            if not os.path.isfile(src):
                continue
            dst = os.path.join(gen, side, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as f:
                f.write(strip_eol(read(src)))
            if os.stat(src).st_mode & 0o111:
                os.chmod(dst, 0o755)

    diff = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "diff", "--no-index", "--", "a", "b"],
        cwd=gen, capture_output=True,
    )
    if diff.returncode not in (0, 1):
        sys.stderr.write(diff.stderr.decode("utf-8", "replace"))
        sys.exit(1)
    open(os.path.join(args.out, "mobile.patch"), "wb").write(diff.stdout)

    shutil.rmtree(os.path.join(args.out, "blob"), ignore_errors=True)
    manifest = []
    for rel in deleted:
        manifest.append("deleted\t-\t-\t" + rel)
    for rel, kind in [(p, "file") for p in text_changed] + [(p, "blob") for p in blob_changed]:
        src = os.path.join(args.ours, rel)
        data = read(src)
        mode = "755" if os.stat(src).st_mode & 0o111 else "644"
        if kind == "file":
            norm = strip_eol(data)
            digest = hashlib.sha256(norm).hexdigest()
        else:
            digest = hashlib.sha256(data).hexdigest()
            dst = os.path.join(args.out, "blob", rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, "wb").write(data)
        manifest.append(f"{kind}\t{mode}\t{digest}\t{rel}")
    manifest.sort(key=lambda line: line.split("\t")[-1])

    open(os.path.join(args.out, "manifest.tsv"), "w", encoding="utf-8").write(
        "\n".join(manifest) + "\n")
    open(os.path.join(args.out, "changed-paths.txt"), "w", encoding="utf-8").write(
        "\n".join(sorted(text_changed + blob_changed + deleted)) + "\n")

    tarball = os.path.join(args.base, "..", args.tarball)
    digest = hashlib.sha256(read(tarball)).hexdigest()
    open(os.path.join(args.out, "upstream-base.txt"), "w", encoding="utf-8").write(
        f"name {args.tarball}\n"
        f"url https://nodejs.org/dist/v24.23.0/{args.tarball}\n"
        f"sha256 {digest}\n")

    shutil.rmtree(gen, ignore_errors=True)
    print(f"text={len(text_changed)} blob={len(blob_changed)} deleted={len(deleted)} "
          f"patch={len(diff.stdout)}B")


if __name__ == "__main__":
    main()
