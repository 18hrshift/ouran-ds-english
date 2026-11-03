#!/usr/bin/env bash
set -euo pipefail

workspace="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
collection="${1:-$workspace/Art_Still_Needs_Translation_20260720}"
flat="$collection/FLAT_EDITABLE_PNGS"

mkdir -p "$flat/01_CORE" "$flat/02_ENVIRONMENT" "$flat/03_CREDITS"

flatten_category() {
    local source_category="$1"
    local destination_category="$2"
    local source_root="$collection/$source_category/rendered_png/non_ui_artwork"
    local source relative flattened destination

    while IFS= read -r -d '' source; do
        # The composed *_sheet images are visual references, not the individual
        # cell/screen canvases that should receive eng.png counterparts.
        [[ "$source" == *_sheet.png ]] && continue

        relative="${source#$source_root/}"
        relative="${relative#composed_ncer/}"
        relative="${relative#composed_nscr/}"
        relative="${relative//\/NCER\//\/}"
        relative="${relative//\/NSCR\//\/}"
        flattened="${relative//\//__}"
        destination="$flat/$destination_category/$flattened"

        if [[ -e "$destination" ]]; then
            if cmp -s "$source" "$destination"; then
                continue
            fi
            echo "Refusing non-identical filename collision: $destination" >&2
            exit 1
        fi
        cp -a "$source" "$destination"
    done < <(find "$source_root" -type f -iname '*.png' -print0 | sort -z)
}

flatten_category "01_CORE_GAMEPLAY" "01_CORE"
flatten_category "02_ENVIRONMENTAL_TEXT" "02_ENVIRONMENT"
flatten_category "03_CREDITS_REVIEW" "03_CREDITS"

echo "Flattened editable artwork in: $flat"
for directory in "$flat"/*; do
    printf '%s: ' "$(basename "$directory")"
    find "$directory" -maxdepth 1 -type f -iname '*.png' | wc -l
done
