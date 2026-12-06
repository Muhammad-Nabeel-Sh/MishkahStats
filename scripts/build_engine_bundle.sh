#!/usr/bin/env bash
# Stage the Python engine for a macOS or Linux installer and (optionally) build it.
# The Windows counterpart is scripts/build_engine_bundle.ps1; both stage the same
# layout under desktop/src-tauri/bundle-resources/:
#
#   python/<platform>/   a relocatable CPython from python-build-standalone,
#                        with engine/requirements.txt installed into it
#   engine/              the engine sources and data (no .venv, tests, R
#                        runtime, caches or local DuckDB files)
#
# desktop/src-tauri/tauri.bundle.conf.json maps these, and the generated
# tauri.r-resources.conf.json maps engine/r/<platform>, into the app's resource directory, where the Tauri shell finds them
# (lib.rs::engine_layout). The bundled R runtime must already exist and be
# relocatable (scripts/build_r_bundle.sh).
#
# Usage:
#   scripts/build_engine_bundle.sh --python-url <install_only .tar.gz URL> \
#       --python-sha256 <hash> [--platform macos-arm64] [--skip-installer]
set -euo pipefail

PY_URL=""
PY_SHA=""
PLATFORM=""
SKIP_INSTALLER=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --python-url) PY_URL="$2"; shift 2 ;;
    --python-sha256) PY_SHA="$2"; shift 2 ;;
    --platform) PLATFORM="$2"; shift 2 ;;
    --skip-installer) SKIP_INSTALLER=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
[[ -n "$PY_URL" && -n "$PY_SHA" ]] || { echo "--python-url and --python-sha256 are required" >&2; exit 2; }
if [[ -z "$PLATFORM" ]]; then
  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) PLATFORM="macos-arm64" ;;
    Darwin-*) PLATFORM="macos-x64" ;;
    *) PLATFORM="linux-x64" ;;
  esac
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE_SRC="$REPO_ROOT/engine"
TAURI_DIR="$REPO_ROOT/desktop/src-tauri"
STAGE="$TAURI_DIR/bundle-resources"
PY_TARGET="$STAGE/python/$PLATFORM"
ENGINE_TARGET="$STAGE/engine"

[[ -x "$ENGINE_SRC/r/$PLATFORM/bin/Rscript" ]] || {
  echo "Bundled R runtime missing: engine/r/$PLATFORM (run scripts/build_r_bundle.sh first)" >&2; exit 1; }
# Tauri's resource copy skips symbolic links without a warning.
if [[ -n "$(find "$ENGINE_SRC/r/$PLATFORM" -type l -print -quit)" ]]; then
  echo "engine/r/$PLATFORM contains symbolic links; rebuild it with scripts/build_r_bundle.sh:" >&2
  find "$ENGINE_SRC/r/$PLATFORM" -type l | head -10 >&2
  exit 1
fi

echo "==> Cleaning $STAGE"
rm -rf "$STAGE"
mkdir -p "$PY_TARGET" "$ENGINE_TARGET"

# ── 1. Relocatable CPython ──────────────────────────────────────────────────
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
ARCHIVE="$TMP/python.tar.gz"
echo "==> Downloading $PY_URL"
curl -fsSL --retry 3 -o "$ARCHIVE" "$PY_URL"
if command -v sha256sum >/dev/null; then ACTUAL="$(sha256sum "$ARCHIVE" | cut -d' ' -f1)"
else ACTUAL="$(shasum -a 256 "$ARCHIVE" | cut -d' ' -f1)"; fi
if [[ "$ACTUAL" != "$(echo "$PY_SHA" | tr 'A-F' 'a-f' | tr -d '[:space:]')" ]]; then
  echo "SHA-256 mismatch for $PY_URL (expected $PY_SHA, got $ACTUAL)" >&2; exit 1
fi
tar -xzf "$ARCHIVE" -C "$TMP"
# install_only archives unpack to a single python/ folder.
cp -R "$TMP/python/." "$PY_TARGET/"

PY="$PY_TARGET/bin/python3"
echo "==> Installing engine requirements into $PY"
"$PY" -m pip install --no-cache-dir --no-warn-script-location \
  -r "$ENGINE_SRC/requirements.txt" -c "$ENGINE_SRC/requirements.lock"

# ── 2. Engine sources ───────────────────────────────────────────────────────
echo "==> Staging engine sources"
rsync -a \
  --exclude '/.venv/' --exclude '/r/*/' --exclude 'tests_auto/' \
  --exclude '__pycache__/' --exclude '.pytest_cache/' \
  --exclude '*.pyc' --exclude '*.duckdb' --exclude '*.duckdb.wal' --exclude '*.log' \
  "$ENGINE_SRC/" "$ENGINE_TARGET/"
# Files the engine reads from the repository's shared/ folder at run time
# (summary_input.py looks in engine/shared/ first).
mkdir -p "$ENGINE_TARGET/shared"
cp "$REPO_ROOT/shared/summary_tests.json" "$ENGINE_TARGET/shared/"

# Record the source revision: an installed app has no git checkout to ask.
SHA="$(git -C "$REPO_ROOT" rev-parse --short HEAD)"
[[ -z "$(git -C "$REPO_ROOT" status --porcelain)" ]] || SHA="$SHA-dirty"
printf '{\n  "git_sha": "%s"\n}\n' "$SHA" > "$ENGINE_TARGET/build_info.json"

# ── 3. Smoke tests: the staged interpreter imports the engine, and the bundled
#      R starts from where it is (no reference to the folder it was built in) ──
echo "==> Smoke test"
( cd "$ENGINE_TARGET" && "$PY" -I -c "import sys; sys.path.insert(0, '.'); import main, analyzer; n = len(analyzer.list_tests()); print('engine OK:', n, 'analyses listed')" )
RHOME="$ENGINE_SRC/r/$PLATFORM" R_HOME="$ENGINE_SRC/r/$PLATFORM" \
  R_LIBS="$ENGINE_SRC/r/$PLATFORM/library" R_LIBS_USER="$ENGINE_SRC/r/$PLATFORM/library" \
  "$ENGINE_SRC/r/$PLATFORM/bin/Rscript" --vanilla -e 'cat("R OK:", R.home(), "\n"); library(jsonlite)
    if (normalizePath(R.home()) != normalizePath(Sys.getenv("RHOME"))) stop("Rscript started the R in ", R.home(), ", not the bundled one")'

# Linux: the .deb must pull in the system libraries R and Python load.
if [[ "$(uname -s)" == Linux ]]; then
  bash "$REPO_ROOT/scripts/linux_deb_depends.sh" "$ENGINE_SRC/r/$PLATFORM" "$PY_TARGET"
fi

# ── 4. Installer ────────────────────────────────────────────────────────────
if [[ "$SKIP_INSTALLER" == 0 ]]; then
  echo "==> Building installer"
  # Only this platform's R goes in: anything else under engine/r (another
  # platform, an old copy kept while rebuilding) would ship too.
  cat > "$TAURI_DIR/tauri.r-resources.conf.json" <<EOF
{
  "bundle": {
    "resources": {
      "../../engine/r/$PLATFORM": "r/$PLATFORM",
      "../../engine/r/licenses": "r/licenses",
      "../../engine/r/manifest.json": "r/manifest.json",
      "../../engine/r/r-lock.json": "r/r-lock.json"
    }
  }
}
EOF
  CONFIGS=(--config src-tauri/tauri.bundle.conf.json --config src-tauri/tauri.r-resources.conf.json)
  # Linux: the generated overlay lists the system libraries R and Python need
  # (scripts/linux_deb_depends.sh).
  [[ -f "$TAURI_DIR/tauri.linux-deps.conf.json" ]] && CONFIGS+=(--config src-tauri/tauri.linux-deps.conf.json)
  # Linux: only the .deb, whose dependencies are declared above (an AppImage or
  # .rpm would need its own).
  [[ "$(uname -s)" == Linux ]] && CONFIGS+=(--bundles deb)
  # macOS: only the .app; the .dmg is made below. Tauri's bundle_dmg.sh ran for
  # 27 minutes on an Intel runner and failed without saying why.
  [[ "$(uname -s)" == Darwin ]] && CONFIGS+=(--bundles app)
  # Updater packages are signed with TAURI_SIGNING_PRIVATE_KEY. Without it
  # (pull requests, forks, a local build) Tauri would refuse to build them, so
  # build the installers alone.
  if [[ -z "${TAURI_SIGNING_PRIVATE_KEY:-}" ]]; then
    echo "==> TAURI_SIGNING_PRIVATE_KEY is not set: building without updater packages"
    CONFIGS+=(--config '{"bundle":{"createUpdaterArtifacts":false}}')
  fi
  ( cd "$REPO_ROOT/desktop" && npm run tauri -- build "${CONFIGS[@]}" )

  if [[ "$(uname -s)" == Darwin ]]; then
    APP="$(ls -d "$TAURI_DIR"/target/release/bundle/macos/*.app | head -1)"
    VERSION="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['version'])" "$TAURI_DIR/tauri.conf.json")"
    ARCH="$([[ "$PLATFORM" == macos-arm64 ]] && echo aarch64 || echo x64)"
    NAME="$(basename "$APP" .app)"
    DMG_DIR="$TAURI_DIR/target/release/bundle/dmg"
    DMG="$DMG_DIR/${NAME}_${VERSION}_${ARCH}.dmg"
    echo "==> Making $DMG"
    # The disk image shows the app next to a shortcut to Applications.
    DMG_SRC="$(mktemp -d)"
    ditto "$APP" "$DMG_SRC/$(basename "$APP")"
    ln -s /Applications "$DMG_SRC/Applications"
    mkdir -p "$DMG_DIR"; rm -f "$DMG"
    # hdiutil sometimes fails with "Resource busy" on GitHub's macOS runners.
    for attempt in 1 2 3; do
      if hdiutil create -volname "$NAME" -srcfolder "$DMG_SRC" -fs HFS+ -format UDZO -ov "$DMG"; then break; fi
      [[ "$attempt" == 3 ]] && { echo "hdiutil could not make $DMG" >&2; exit 1; }
      echo "hdiutil failed (attempt $attempt); retrying in 20 s" >&2; sleep 20
    done
    rm -rf "$DMG_SRC"
    hdiutil verify "$DMG"
  fi
  # Check that R, Python and the engine all reached the installer: on macOS
  # inside the .app, on Linux in the .deb's file list.
  NEEDS=("r/$PLATFORM/bin/Rscript" "python/$PLATFORM/bin/python3"
         engine/main.py engine/build_info.json engine/shared/summary_tests.json)
  if [[ "$(uname -s)" == Darwin ]]; then
    RES="$(ls -d "$TAURI_DIR"/target/release/bundle/macos/*.app | head -1)/Contents/Resources"
    for need in "${NEEDS[@]}"; do
      [[ -e "$RES/$need" ]] || { echo "installer resources incomplete: $need missing" >&2; exit 1; }
    done
  else
    DEB="$(ls "$TAURI_DIR"/target/release/bundle/deb/*.deb | head -1)"
    LISTING="$(dpkg-deb -c "$DEB" | awk '{print $NF}')"
    for need in "${NEEDS[@]}"; do
      grep -q -- "/$need\$" <<<"$LISTING" || { echo "installer resources incomplete: $need missing from $DEB" >&2; exit 1; }
    done
  fi
  echo "==> Installer resources verified (R, Python, engine)"
  # Signed build: every updater package (macOS .app.tar.gz, Linux .deb) needs
  # its .sig beside it, or the in-app updater cannot install it.
  if [[ -n "${TAURI_SIGNING_PRIVATE_KEY:-}" ]]; then
    shopt -s nullglob
    if [[ "$(uname -s)" == Darwin ]]; then PKGS=("$TAURI_DIR"/target/release/bundle/macos/*.app.tar.gz)
    else PKGS=("$TAURI_DIR"/target/release/bundle/deb/*.deb); fi
    shopt -u nullglob
    [[ ${#PKGS[@]} -gt 0 ]] || { echo "no updater package was produced" >&2; exit 1; }
    for pkg in "${PKGS[@]}"; do
      [[ -f "$pkg.sig" ]] || { echo "updater signature missing: $pkg.sig" >&2; exit 1; }
    done
    echo "==> Updater packages signed (${#PKGS[@]})"
  fi
  find "$TAURI_DIR/target/release/bundle" -maxdepth 2 -type f \( -name '*.dmg' -o -name '*.deb' -o -name '*.tar.gz' -o -name '*.sig' -o -name '*.AppImage' -o -name '*.rpm' \) -print
fi

echo "==> Staged $(du -sh "$STAGE" | cut -f1) in $STAGE"
