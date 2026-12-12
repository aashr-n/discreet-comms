#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REF_DIR="$ROOT_DIR/references"
mkdir -p "$REF_DIR"

REPOS=(
  "https://github.com/facebookresearch/generic-neuromotor-interface.git"
  "https://github.com/facebookresearch/emg2qwerty.git"
  "https://github.com/facebookresearch/emg2pose.git"
  "https://github.com/google/audio-to-tactile.git"
  "https://github.com/Human-Computer-Integration-Lab/RingIO.git"
  "https://github.com/aid-lab-org/TactDeform.git"
  "https://github.com/OpenBCI/OpenBCI_Ganglion_Library.git"
  "https://github.com/OpenBCI/Ganglion_Hardware_Design_Files.git"
  "https://github.com/TeamGleason/SpeakFaster.git"
  "https://github.com/upsidedownlabs/BioAmp-EXG-Pill.git"
)

for url in "${REPOS[@]}"; do
  name="$(basename "$url" .git)"
  if [ -d "$REF_DIR/$name/.git" ]; then
    echo "Already cloned: references/$name"
  else
    echo "Cloning $url -> references/$name"
    git clone --depth 1 "$url" "$REF_DIR/$name"
  fi
done
