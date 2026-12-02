#!/usr/bin/env bash

set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd -- "$script_dir/.." && pwd)"
cd "$repo_root"

for file in concatenated_output.txt custome.css; do
    if [[ -e "$file" ]]; then
        rm -f -- "$file"
        echo "Removed $file"
    fi
done

for file in .hermes-tmp.*; do
    if [[ -e "$file" ]]; then
        rm -f -- "$file"
        echo "Removed $file"
    fi
done

echo "Junk cleanup complete"
