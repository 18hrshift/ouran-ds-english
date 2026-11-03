#!/usr/bin/env bash
set -euo pipefail

workspace="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
out="${1:-$workspace/Art_Still_Needs_Translation_20260720}"

mkdir -p "$out"

copy_tree_item() {
    local category="$1"
    local source="$2"
    local relative="${source#$workspace/}"
    local destination="$out/$category/$relative"

    [[ -e "$source" ]] || return 0
    mkdir -p "$(dirname "$destination")"
    cp -a "$source" "$destination"
}

copy_asset() {
    local category="$1"
    local family="$2"
    local name="$3"
    local file

    while IFS= read -r -d '' file; do
        copy_tree_item "$category/raw_assets" "$file"
    done < <(find "$workspace/Game Files/$family" -type f -name "$name.*" -print0)

    while IFS= read -r -d '' file; do
        copy_tree_item "$category/rendered_png" "$file"
    done < <(find \
        "$workspace/art_work/composed_ncer" \
        "$workspace/non_ui_artwork/composed_ncer" \
        -type d -name "$name" -path "*/${family#data/}/*" -print0 2>/dev/null)

    while IFS= read -r -d '' file; do
        copy_tree_item "$category/rendered_png" "$file"
    done < <(find "$workspace/non_ui_artwork/composed_nscr" -type f \
        -name "$name.png" -path "*/${family#data/}/*" -print0 2>/dev/null)

    while IFS= read -r -d '' file; do
        copy_tree_item "$category/tile_sheets" "$file"
    done < <(find "$workspace/non_ui_artwork/exported_sheets" -type f \
        -name "$name.png" -path "*/${family#data/}/*" -print0 2>/dev/null)
}

# Core story, menu, gallery, and minigame text.
for name in Title sc01 ev800{1..9} ev801{0..2} ev8020 zk0{1..3}; do
    copy_asset "01_CORE_GAMEPLAY" "data/bg/BG_MAIN" "$name"
done

copy_asset "01_CORE_GAMEPLAY" "data/bg/BG_SUB" "movie_back"

for name in calendar_5 calendar_6; do
    copy_asset "01_CORE_GAMEPLAY" "data/minigame/calendar" "$name"
done

copy_asset "01_CORE_GAMEPLAY" "data/minigame/chs" "chs_next"

for name in graph_back graph_back2 graph_love_frame graph_love_title graph_sys_button; do
    copy_asset "01_CORE_GAMEPLAY" "data/minigame/graph" "$name"
done

for name in view_bg_kuji view_bg_title view_bg_viewer view_kuji_status view_nameplate view_sys_button; do
    copy_asset "01_CORE_GAMEPLAY" "data/minigame/viewer" "$name"
done

for name in {01..22} ed11 ed12 ed21 ed22 ed31 ed32 ed41 ed42 ed51 ed52 ed61 ed62 ed71; do
    copy_asset "01_CORE_GAMEPLAY" "data/minigame/mv_bg" "$name"
done

# Smaller Japanese signs, schedules, menus, and room labels baked into scenery.
for name in bg37_a bg37_b bg39_a bg40_a bg41_a bg67_a bg68_a bg69_a bg70_a bg72_a bg73_a bg81_a bg82_a; do
    copy_asset "02_ENVIRONMENTAL_TEXT" "data/bg/BG_MAIN" "$name"
done

# Credits: translate roles/headings and transliterate names; do not freely translate names.
for name in ED_CM01 ED_CM07 ED_NM{01..29}; do
    copy_asset "03_CREDITS_REVIEW" "data/chr" "$name"
done

echo "Gathered untranslated artwork in: $out"
find "$out" -type f | wc -l | awk '{print "Files copied: " $1}'
