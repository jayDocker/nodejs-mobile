#!/usr/bin/env python3
"""Patch generated gyp makefiles so host tools build for x86_64.

gyp's xcode_emulation defaults ARCHS to i386 for the iOS flavor, which
mismatches the x86_64 host libraries (libuv) at link time. The host
toolchain on the build machine is x86_64, so rewrite the arch token in
the generated *.host.mk files before invoking make.
"""

import glob
import sys

root = sys.argv[1] if len(sys.argv) > 1 else "out"
old = "\n\ti386 \\\n"
new = "\n\tx86_64 \\\n"

patched = 0
for path in glob.glob(root + "/**/*.host.mk", recursive=True):
    text = open(path).read()
    updated = text.replace(old, new)
    if updated != text:
        open(path, "w").write(updated)
        patched += 1

print("fix_host_arch: patched %d host makefiles" % patched)
