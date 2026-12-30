#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Fetches the FPGA design this project builds on: https://github.com/avg67/nkc (GPL-3), at a fixed commit.
# Only the folder that is needed, about 120 MB instead of 550 MB. Safe to run again.
#   sh tools/fetch_external.sh
set -e
cd "$(dirname "$0")/.."
URL=https://github.com/avg67/nkc
COMMIT=e15425964f9f4b5ccff821688b92b92ecb22a3a4
DIR=external/avg67-nkc
if [ ! -d "$DIR/.git" ]; then
  mkdir -p external
  git clone --quiet --filter=blob:none --no-checkout "$URL" "$DIR"
  git -C "$DIR" sparse-checkout set tang_nano_20k/NKC_68k16_Z80
fi
git -C "$DIR" cat-file -e "$COMMIT^{commit}" 2>/dev/null || git -C "$DIR" fetch --quiet origin "$COMMIT"
git -C "$DIR" checkout --quiet --detach "$COMMIT"
echo "external/avg67-nkc is at $(git -C "$DIR" rev-parse --short HEAD)"
