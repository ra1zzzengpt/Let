#!/usr/bin/env bash
set -euo pipefail
# Upstream v0.9.7; patch changes rendering only, never authentication or lock ownership.
revision=74efcdc96ee6d08480815064dab5112e0101eb1a
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
patch_id=$(sha256sum "$here/material-lock.patch" | cut -c1-12)
cache=${HOMELET_LOCK_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/homelet/material-lock/$patch_id}
mkdir -p "$cache"
if [[ ! -d $cache/source/.git ]]; then
    git clone --depth 1 --branch v0.9.7 https://github.com/hyprwm/hyprlock.git "$cache/source"
fi
[[ $(git -C "$cache/source" rev-parse HEAD) == "$revision" ]] || { echo 'Unexpected upstream revision' >&2; exit 1; }
if git -C "$cache/source" apply --reverse --check "$here/material-lock.patch" 2>/dev/null; then
    : # Current patch already present.
else
    git -C "$cache/source" apply --check "$here/material-lock.patch"
    git -C "$cache/source" apply "$here/material-lock.patch"
fi
cmake_extra=()
if ! command -v hyprwayland-scanner >/dev/null 2>&1; then
    scanner_root=${XDG_CACHE_HOME:-$HOME/.cache}/homelet/material-lock/hyprwayland-scanner-v0.4.5
    if [[ ! -x $scanner_root/prefix/bin/hyprwayland-scanner ]]; then
        mkdir -p "$scanner_root"
        if [[ ! -d $scanner_root/source/.git ]]; then
            git clone --depth 1 --branch v0.4.5 https://github.com/hyprwm/hyprwayland-scanner.git "$scanner_root/source"
        fi
        cmake -S "$scanner_root/source" -B "$scanner_root/build" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$scanner_root/prefix"
        cmake --build "$scanner_root/build" -j "${HOMELET_BUILD_JOBS:-4}"
        cmake --install "$scanner_root/build"
    fi
    export PATH="$scanner_root/prefix/bin:$PATH"
    cmake_extra+=(-DCMAKE_PREFIX_PATH="$scanner_root/prefix")
fi
cmake -S "$cache/source" -B "$cache/build" -DCMAKE_BUILD_TYPE=Release "${cmake_extra[@]}"
cmake --build "$cache/build" -j "${HOMELET_BUILD_JOBS:-4}"
"$cache/build/hyprlock" --version
destination=${HOMELET_LOCK_DEST:-$HOME/.local/lib/homelet}
install -d "$destination"
install -m 755 "$cache/build/hyprlock" "$destination/hyprlock.new"
mv "$destination/hyprlock.new" "$destination/hyprlock"
touch "$destination/lock-widgets-v1"
echo 'Material lock installed; system Hyprlock remains available as fallback.'
