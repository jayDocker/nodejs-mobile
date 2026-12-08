# Node.js for Mobile Apps recipe

This directory pins how the mobile tree is derived from an upstream Node.js
release, so a Node upgrade is a re-generation instead of archaeology.

Layout:

| File | Purpose |
| --- | --- |
| `upstream-base.txt` | Pinned release tarball (name, url, sha256). |
| `mobile.patch` | Unified diff for every changed text file (`a/a/… b/b/…`, apply with `git apply -p2`). |
| `blob/<path>` | Raw sidecars for binary changes that a text diff cannot carry. |
| `manifest.tsv` | One line per produced path: `TYPE`, mode, sha256, path. `TYPE` is `file` (text, compared after CRLF→LF), `blob` (raw bytes) or `deleted` (path must be absent). |
| `changed-paths.txt` | Human-readable list of the covered paths. |
| `prepare.sh` | Downloads the pinned tarball, extracts it, applies the recipe, verifies the manifest. |
| `generate.py` | Re-generates the artifacts above from a pristine tree plus the current checkout. |
| `apply_recipe.py` | The replay engine used by `prepare.sh`. |

## Usage

```sh
./recipe/prepare.sh build/recipe-work
```

The script fails unless the produced tree matches `manifest.tsv` exactly (for
the covered paths). It never touches paths outside the manifest.

## Scope

Covered: every file in the upstream release tarball that the mobile tree
changes or removes, plus the mobile-only files listed in `generate.py`
(`README.md`, `android-configure`, `android-patches/`, `doc_mobile/`,
`tools/android_build.sh`, `tools/ios*`, `tools/mobile-test/`, the mobile
version header, mobile tests and mobile workflows).

Not covered: files that exist only in the Node git repository (issue templates,
CI configs, submodule docs, …). Those keep coming from the fork history; they do
not affect a compile. This is the deliberate trade-off for using the release
tarball as the base: it is small, checksummed and stable, whereas the git tree
could not be fetched reliably here and its eol attributes produce thousands of
false diffs.

## Upgrading Node

1. Download the new release tarball and extract it.
2. Export the current tree (`git archive HEAD | tar -x -C /tmp/ours`).
3. Regenerate:

   ```sh
   python3 recipe/generate.py \
     --base /tmp/node-vX.Y.Z \
     --ours /tmp/ours \
     --out recipe \
     --tarball node-vX.Y.Z.tar.xz
   ```

4. Replay into a clean directory and commit the regenerated recipe with the
   upgrade commit.

`generate.py` refuses to produce a patch when a changed file is binary; it
writes those to `blob/` instead. EOL-only differences are ignored.

## Relation to the fogtape recipe

Same model as `fogtape/nodejs-mobile` (pinned base + patch series + verified
product), adapted to this fork: the base is the official release tarball rather
than a Node git commit, and the product is verified by a per-path manifest
instead of a whole-tree hash. See `doc_mobile/PATCHES.md` for what each covered
file changes.
