#!/usr/bin/env bash
# Preview build for GitHub Pages when Pages serves the repository root of this
# branch: the site lives in /docs, the root only redirects there.
# Result: https://<user>.github.io/<repo>/  →  /<repo>/docs/
set -euo pipefail
cd "$(dirname "$0")/.."
REPO_PATH="${1:-/zablotskyy/}"
python3 build.py --base "${REPO_PATH}docs/" --noindex
cp docs/404.html 404.html      # GitHub serves the root 404.html for missing URLs
touch .nojekyll                # serve files as-is, no Jekyll
