#!/usr/bin/env bash
# Build the bundled R runtime for Statistics Desktop (macOS / Linux).
#
# Copies a local R installation into engine/r/<platform>/ and installs the
# pinned packages from engine/r/manifest.json into its library/.
#
# Usage:
#   scripts/build_r_bundle.sh --r-home /Library/Frameworks/R.framework/Resources \
#                             --platform macos-arm64
set -euo pipefail

R_HOME_SRC=""
PLATFORM=""
CRAN_REPO="https://cloud.r-project.org"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --r-home) R_HOME_SRC="$2"; shift 2 ;;
    --platform) PLATFORM="$2"; shift 2 ;;
    --cran) CRAN_REPO="$2"; shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$R_HOME_SRC" ]]; then echo "--r-home is required" >&2; exit 2; fi
if [[ -z "$PLATFORM" ]]; then
  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) PLATFORM="macos-arm64" ;;
    Darwin-*) PLATFORM="macos-x64" ;;
    *) PLATFORM="linux-x64" ;;
  esac
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="$REPO_ROOT/engine/r/$PLATFORM"
MANIFEST="$REPO_ROOT/engine/r/manifest.json"

if [[ -d "$TARGET" ]]; then rm -rf "$TARGET"; fi
mkdir -p "$TARGET"

echo "Copying R runtime -> $TARGET"
cp -R "$R_HOME_SRC"/. "$TARGET"/

for d in doc tests html po; do
  [[ -d "$TARGET/$d" ]] && rm -rf "$TARGET/$d"
done

PKGS=$(python3 -c "import json;print(','.join('\"%s\"'%p['name'] for p in json.load(open('$MANIFEST'))['packages']))")
LIB="$TARGET/library"
RSCRIPT="$TARGET/bin/Rscript"

TMP_R="$(mktemp /tmp/statsdesktop_install_r_pkgs.XXXXXX.R)"
cat > "$TMP_R" <<EOF
.libPaths('$LIB')
options(repos = c(CRAN = '$CRAN_REPO'), Ncpus = max(1L, parallel::detectCores() - 1L))
need <- c($PKGS)
missing <- need[!vapply(need, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) install.packages(missing, lib = .libPaths()[1])
ok <- vapply(need, requireNamespace, logical(1), quietly = TRUE)
if (!all(ok)) stop(paste('missing packages:', paste(need[!ok], collapse = ', ')))
cat('R bundle ready\n')
EOF

echo "Installing pinned packages (this can take a while)..."
"$RSCRIPT" --vanilla "$TMP_R"
rm -f "$TMP_R"

BUILT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
python3 - "$MANIFEST" "$BUILT" <<'PY'
import json, sys
path, built = sys.argv[1], sys.argv[2]
data = json.load(open(path))
data["built"] = built
json.dump(data, open(path, "w"), indent=2)
PY
printf 'built=%s\nplatform=%s\n' "$BUILT" "$PLATFORM" > "$TARGET/VERSION"

echo "Done: $TARGET"
