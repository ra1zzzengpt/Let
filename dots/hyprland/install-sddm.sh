#!/usr/bin/env bash
set -Eeuo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
theme=/usr/share/sddm/themes/minimal-hyprland
conf=/etc/sddm.conf.d/99-minimal-hyprland.conf
backup_root=/var/lib/homelet/sddm-backups
source_theme=$repo/config/sddm/minimal-hyprland
sources=("$source_theme/"{Main.qml,PasswordFeedback.qml,metadata.desktop,theme.conf,wallpaper.png,petal.png,Xsetup}
         "$repo/config/waybar/settings-logo.svg"
         "$repo/config/hypr/material/"{homelet_bubble.ttf,FONT-LICENSE.txt})

configuration() {
    printf '# Managed by minimal-hyprland\n[Theme]\nCurrent=minimal-hyprland\n[X11]\nDisplayCommand=/usr/share/sddm/themes/minimal-hyprland/Xsetup\n'
}

if [[ -L $conf ]] || { [[ -e $conf ]] && ! grep -qx '# Managed by minimal-hyprland' "$conf"; }; then
    echo "Refusing to overwrite $conf" >&2; exit 1
fi
if [[ -L $theme || -L $theme/.minimal-hyprland || ( -e $theme && ! -f $theme/.minimal-hyprland ) ]]; then
    echo "Refusing to overwrite $theme" >&2; exit 1
fi
for file in "${sources[@]}"; do
    [[ -f $file && ! -L $file ]] || { echo "Missing SDDM asset: ${file##*/}" >&2; exit 1; }
done

# Unprivileged check: 0 = identical, 2 = installation needed, 1 = unsafe/incomplete.
if [[ ${1:-} == --check ]]; then
    [[ -f $conf && -x $theme/Xsetup ]] || exit 2
    configuration | cmp -s - "$conf" || exit 2
    for file in "${sources[@]}"; do
        cmp -s "$file" "$theme/${file##*/}" || exit 2
    done
    exit 0
fi
[[ $EUID == 0 ]] || { echo 'Run as root.' >&2; exit 1; }
install -d -m 755 "${theme%/*}" "${conf%/*}"
install -d -m 700 "$backup_root"
backup=$(mktemp -d "$backup_root/$(date +%Y%m%d-%H%M%S)-XXXXXX")
if [[ -d $theme ]]; then cp -a "$theme" "$backup/theme"; fi
if [[ -e $conf ]]; then cp -a "$conf" "$backup/99-minimal-hyprland.conf"; fi

# Stage on the destination filesystems. Leave the login manager running.
stage=$(mktemp -d "${theme%/*}/.let-XXXXXX")
new_conf=''
activated=false
cleanup() {
    if $activated; then mv -- "$theme" "$stage/failed"; fi
    if [[ -d $stage/previous ]]; then mv -- "$stage/previous" "$theme"; fi
    rm -rf -- "$stage"
    if [[ -n $new_conf ]]; then rm -f -- "$new_conf"; fi
}
trap cleanup EXIT
new_conf=$(mktemp "${conf%/*}/.let-XXXXXX")
configuration > "$new_conf"
chmod 644 "$new_conf"
if [[ -d $theme ]]; then cp -a "$theme" "$stage/new"; else mkdir "$stage/new"; fi
chmod 755 "$stage/new"
install -m 644 "${sources[@]}" "$stage/new/"
chmod 755 "$stage/new/Xsetup"
touch "$stage/new/.minimal-hyprland"
if [[ -d $theme ]]; then mv -- "$theme" "$stage/previous"; fi
mv -T -- "$stage/new" "$theme"
activated=true
mv -fT -- "$new_conf" "$conf"
trap - EXIT
rm -rf -- "$stage"
echo 'SDDM theme installed; it will appear at the next login screen.'
echo "Previous theme saved in $backup"
