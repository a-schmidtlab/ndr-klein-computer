#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Builds the FPGA configuration out/fpga/impl/pnr/nkc_z80.fs (about 40 s). Needs gw_sh (Gowin EDA) in the PATH.
set -e
cd "$(dirname "$0")/.."
python3 fpga/integrate.py
cp fpga/gowin.tcl out/fpga/
rm -f out/fpga/impl/pnr/nkc_z80.fs
(cd out/fpga && gw_sh gowin.tcl > gowin.log 2>&1) || true
if grep '^ERROR' out/fpga/gowin.log || [ ! -s out/fpga/impl/pnr/nkc_z80.fs ]; then
  echo "Build failed, see out/fpga/gowin.log"; exit 1
fi
python3 fpga/timing_report.py
