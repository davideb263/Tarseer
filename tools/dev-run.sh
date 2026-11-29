#!/usr/bin/env bash
# Run a development build of Tarseer straight from build-dir, without
# installing it, so it never replaces the Tarseer installed from a repository.
#
# Usage: tools/dev-run.sh [--build] [flatpak-build options...] [command [args...]]
#   --build   first (re)build build-dir with flatpak-builder (no --install)
#   options   extra `flatpak build` options, e.g. --env=LANGUAGE=it
#   command   what to run inside the sandbox (default: tarseer)
#
# If TARSEER_DEV_ROOT is set, that folder is created, shared with the sandbox
# and passed on, so the build uses it instead of the real ~/.local.
#
# Examples:
#   TARSEER_DEV_ROOT=$HOME/tarseer-dev tools/dev-run.sh --build
#   TARSEER_DEV_ROOT=$HOME/tarseer-dev tools/dev-run.sh tarseer --background --check-now
#   TARSEER_DEV_ROOT=$DEV tools/dev-run.sh python3 "$PWD/tools/dev_screenshot.py" "$DEV/shot.png" --check
#
# `flatpak build` applies the manifest's filesystem and network permissions;
# the display, the session bus (own name + portals) and the tools folder are
# added here. It runs on the SDK instead of the Platform runtime, and it isn't
# listed by `flatpak ps`: stop it like any other process (timeout, Ctrl+C).
set -euo pipefail

APP_ID=io.github.davideb263.Tarseer
cd "$(dirname "$0")/.."
REPO=$PWD

if [[ "${1:-}" == "--build" ]]; then
    shift
    flatpak-builder --force-clean build-dir "$APP_ID.json"
fi
[[ -f build-dir/metadata ]] || { echo "No build in build-dir: run with --build first" >&2; exit 1; }

OPTIONS=(
    --share=ipc --socket=wayland --socket=fallback-x11 --device=dri
    --own-name="$APP_ID" --talk-name='org.freedesktop.portal.*'
    --filesystem="$REPO/tools:ro"
)
if [[ -n "${TARSEER_DEV_ROOT:-}" ]]; then
    mkdir -p "$TARSEER_DEV_ROOT"
    DEV=$(realpath "$TARSEER_DEV_ROOT")
    OPTIONS+=(--filesystem="$DEV" --env=TARSEER_DEV_ROOT="$DEV")
fi
while [[ "${1:-}" == --* ]]; do
    OPTIONS+=("$1")
    shift
done
[[ $# -gt 0 ]] || set -- tarseer

exec flatpak build "${OPTIONS[@]}" build-dir "$@"
