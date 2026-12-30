#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Simulates the whole computer: avg67's design with the Z80 bus interface, a Z80 and an SDRAM. Exit code 0 = passed.
#   sh fpga/sim/system.sh build     integrate, check pins, analyse and elaborate everything
#   sh fpga/sim/system.sh wait      also: longest wait time for the SDRAM under full load, 8 cases
#   sh fpga/sim/system.sh test      also: test program instead of Flomon, 7 cases, about 1 minute
#   sh fpga/sim/system.sh flomon    also: boots the original software: Flomon, key 3, Grundprogramm; 3 clocks, about 9 minutes
#   sh fpga/sim/system.sh program FILE   also: runs your own Z80 program, the screen goes to out/system/screen.png (minutes)
# Results go to out/system/. Needs GHDL, Python 3 and once: sh tools/fetch_external.sh
set -e
cd "$(dirname "$0")/../.."
V=external/avg67-nkc/tang_nano_20k/NKC_68k16_Z80/VHDL
[ -d "$V" ] || { echo "Run 'sh tools/fetch_external.sh' first."; exit 2; }
B=out/system; mkdir -p "$B/lib"
P=fpga/sim/test_program.mac
if [ "$1" = program ]; then P=$2; [ -f "$P" ] || { echo "Which program? Example: sh fpga/sim/system.sh program examples/hello.mac"; exit 2; }; fi
python3 fpga/integrate.py
python3 fpga/sim/check_pins.py
python3 tools/z80asm.py "$P" -o "$B/test.bin" > "$B/asm.txt" || { cat "$B/asm.txt"; exit 1; }
python3 -c "import sys;open(sys.argv[2],'w').write('\n'.join(map(str,open(sys.argv[1],'rb').read()))+'\n')" "$B/test.bin" "$B/test.txt"
python3 fpga/sim/make_z80_model.py $V/t80/T80a.vhd "$B/T80a_model.vhd"
python3 fpga/sim/convert_sdram.py $V/vhdl/rtl/FPGA/sdram.v "$B/sdram_core.v"
ghdl synth --out=vhdl "$B/sdram_core.v" -e sdram_core > "$B/sdram_core.vhd"

# File list from the integration step; the models replace encrypted blocks and Verilog
DESIGN=$(grep '\.vhd$' out/fpga/files.txt | grep -v -e dual_video_fifo -e ps2_fifo -e /gdp_video -e /grund_rom)
# GHDL insists on a space before the unit; this only concerns a check for simulation
sed 's/>=100ns/>=100 ns/' $V/GDP936X/vhdl/rtl/gdp_video.vhd > "$B/gdp_video.vhd"
python3 fpga/sim/shorten_grund.py $V/../Z80/software/flomon/grund_rom.vhd "$B/grund_rom.vhd"
O="--std=08 -frelaxed -fsynopsys -Wno-hide -Wno-library -Wno-shared -Wno-specs -Wno-runtime-error --workdir=$B/lib"
rm -f "$B"/lib/*.cf
# GHDL with the mcode backend keeps the compiled design in memory and has no option for a program file
if ghdl --version | grep -q mcode; then make_tb() { ghdl -m $O "$2"; }; else make_tb() { ghdl -m $O -o "$1" "$2"; }; fi
ghdl -i $O $V/t80/T80_Pack.vhd $V/t80/T80_ALU.vhd $V/t80/T80_MCode.vhd $V/t80/T80_Reg.vhd $V/t80/T80.vhd "$B/T80a_model.vhd" \
  "$B/sdram_core.vhd" "$B/gdp_video.vhd" "$B/grund_rom.vhd" fpga/sim/gowin_models.vhd $DESIGN fpga/sim/z80_board.vhd fpga/sim/tb_system.vhd fpga/sim/tb_wait_time.vhd
rm -f "$B/tb" "$B/tb_wait_time"
make_tb "$B/tb" tb_system > "$B/build.txt" 2>&1 || { cat "$B/build.txt"; exit 1; }
make_tb "$B/tb_wait_time" tb_wait_time >> "$B/build.txt" 2>&1 || { cat "$B/build.txt"; exit 1; }
# With mcode a small script takes the place of the program
for n in tb:tb_system tb_wait_time:tb_wait_time; do
  [ -x "$B/${n%:*}" ] || { printf '#!/bin/sh\nexec ghdl -r %s %s "$@"\n' "$O" "${n#*:}" > "$B/${n%:*}"; chmod +x "$B/${n%:*}"; }
done
echo "Whole design analysed and elaborated"

run() {     # $1 = name, rest = generics
  n=$1; shift
  "$B/tb" "$@" -gLOG_FILE="$B/ports_$n.txt" --ieee-asserts=disable-at-0 > "$B/run_$n.txt" 2>&1 || true
}
result() { sed -n 's/.*(report note): /  /p; s/.*(report error): /  /p; s/.*(assertion error): /  /p' "$1"; }

case "${1:-test}" in
build)      # also as VHDL-93, in case Gowin EDA is not set to VHDL-2008
  mkdir -p "$B/lib93"; rm -f "$B"/lib93/*.cf
  O="--std=93c -frelaxed -fsynopsys -fexplicit -Wno-hide -Wno-library -Wno-runtime-error --workdir=$B/lib93"
  ghdl -i $O "$B/sdram_core.vhd" "$B/gdp_video.vhd" "$B/grund_rom.vhd" fpga/sim/gowin_models.vhd $DESIGN
  make_tb "$B/lib93/top" nkc_gowin_top > "$B/build93.txt" 2>&1
  echo "also elaborated as VHDL-93" ;;
wait)
  rm -f "$B"/wait_*.txt
  for c in 0:0:0 0:0:1 0:0:2 0:20:0 0:20:2 10:20:0 64:0:2 64:20:2; do
    IFS=: read video pause kind <<EOT
$c
EOT
    "$B/tb_wait_time" -gVIDEO_PAUSE=$video -gGPU_PAUSE=$pause -gGPU_WRITES=$kind --ieee-asserts=disable-at-0 > "$B/wait_$c.txt" 2>&1 || true &
  done
  wait
  for f in "$B"/wait_*.txt; do result "$f"; done
  [ "$(grep -l PASSED "$B"/wait_*.txt | wc -l)" -eq 8 ] ;;
test)
  rm -f "$B"/run_test_*.txt
  for c in Z84C0004:1:0 Z84C0008:1:0 Z84C0008:0:0 Z84C0020:2:0 Z84C0008:1:1 Z84C0010:1:2 Z84C0020:0:2; do
    IFS=: read cpu t s <<EOT
$c
EOT
    run "test_${cpu}_${t}_$s" -gCPU_TYPE=$cpu -gTIMING=$t -gSPEED=$s -gTESTROM=true -gLIMIT_MS=60 &
  done
  wait
  for f in "$B"/run_test_*.txt; do echo "$f"; result "$f"; done
  n=$(grep -l 'PASSED Z84' "$B"/run_test_*.txt | wc -l)
  echo "$n of 7 runs passed"; [ "$n" -eq 7 ] ;;
flomon)     # three clock speeds at once; uses a copy of the program so that a new build does not disturb the runs
  cp "$B/tb" "$B/tb_flomon"; rm -f "$B"/run_flomon*.txt
  for c in Z84C0008:0:true Z84C0008:1:false Z84C0010:2:false; do
    IFS=: read cpu s picture <<EOT
$c
EOT
    "$B/tb_flomon" -gCPU_TYPE=$cpu -gSPEED=$s -gPICTURE=$picture -gTESTROM=false -gKEYS=3 -gLIMIT_MS=400 -gLOG_FILE="$B/ports_flomon_$s.txt" \
      --ieee-asserts=disable-at-0 > "$B/run_flomon_$s.txt" 2>&1 || true &
  done
  wait
  for s in 0 1 2; do
    result "$B/run_flomon_$s.txt"
    python3 fpga/sim/screen_text.py "$B/ports_flomon_$s.txt" 'FLOMON 20170501' '3 = GP' 'RDK-Grundprogramm' '2 = starten' > "$B/text_flomon_$s.txt"
    grep -q 'PASSED Z84' "$B/run_flomon_$s.txt"
  done ;;
program)
  echo "Running $P ..."
  rm -f "$B/screen.ppm" "$B/screen.png"
  run program -gCPU_TYPE=Z84C0008 -gTESTROM=true -gRESET_BUTTON=false -gPICTURE=true -gLIMIT_MS=200
  result "$B/run_program.txt"
  python3 fpga/sim/screen_text.py "$B/ports_program.txt"
  grep -q 'PASSED Z84' "$B/run_program.txt"
  python3 tools/ppm2png.py "$B/screen.ppm" "$B/screen.png"
  echo "Picture: $B/screen.png" ;;
*) sed -n '4,8p' "$0"; exit 2 ;;
esac
