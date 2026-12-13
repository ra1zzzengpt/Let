#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
cache=${XDG_CACHE_HOME:-$HOME/.cache}/minimal-hyprland
runtime=${XDG_RUNTIME_DIR:?A Wayland user session is required}
db=$cache/clipboard.db
history=(cliphist -db-path "$db" -max-items 200 -min-store-length 1)
case ${1:-menu} in
    watch)
        mkdir -p -- "$cache"
        # Separate locks preserve the existing text watcher and add image history.
        flock -n -F "$runtime/minimal-hyprland-clipboard.lock" \
            wl-paste --type text --watch "${history[@]}" store &
        flock -n -F "$runtime/minimal-hyprland-clipboard-images.lock" \
            wl-paste --type image --watch "${history[@]}" store &
        wait
        ;;
    menu)
        nohup bash "$0" watch >/dev/null 2>&1 </dev/null &
        exec python3 "${XDG_CONFIG_HOME:-$HOME/.config}/waybar/popups.py" clipboard
        ;;
    *) printf 'Usage: bash clipboard.sh [watch|menu]\n' >&2; exit 2 ;;
esac
