#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Simulates the Z80 bus interface on its own. Exit code 0 = everything passed.
#   sh fpga/sim/interface.sh            4 Z80 types, 4 / 6.67 / 8 MHz, 3 timing cases each: 27 runs
#   sh fpga/sim/interface.sh sweep      values in between: Z80 delays 10 to 100 %, shifters with pins 1 to 13 ns, 270 runs
#   sh fpga/sim/interface.sh mutants    builds in 17 faults on purpose; the test bench must find every one
#   sh fpga/sim/interface.sh speed      mean clock with a short memory wait time
#   sh fpga/sim/interface.sh wave       one run with waveform: out/sim/interface.ghw for GTKWave or Surfer
# Needs GHDL, Python 3 and once: sh tools/fetch_external.sh
set -e
cd "$(dirname "$0")/../.."
T80=external/avg67-nkc/tang_nano_20k/NKC_68k16_Z80/VHDL/t80
[ -d "$T80" ] || { echo "Run 'sh tools/fetch_external.sh' first."; exit 2; }
B=out/sim; mkdir -p "$B"
python3 tools/z80asm.py fpga/sim/test_program.mac -o "$B/test.bin" > "$B/asm.txt"
python3 -c "import sys;open(sys.argv[2],'w').write('\n'.join(map(str,open(sys.argv[1],'rb').read()))+'\n')" "$B/test.bin" "$B/rom.txt"
python3 fpga/sim/make_z80_model.py $T80/T80a.vhd "$B/T80a_model.vhd"

build() {   # $1 = work folder, $2 = source file of the interface
  mkdir -p "$1"; rm -f "$1"/*.cf "$1"/*.o "$1"/tb
  O="--std=08 -frelaxed -fsynopsys -Wno-hide -Wno-library --workdir=$1"
  ghdl -a $O $T80/T80_Pack.vhd $T80/T80_ALU.vhd $T80/T80_MCode.vhd $T80/T80_Reg.vhd $T80/T80.vhd "$B/T80a_model.vhd" \
    "$2" fpga/sim/z80_board.vhd fpga/sim/tb_z80_bus_interface.vhd
  ghdl -e $O -o "$1/tb" tb_z80_bus_interface
  # GHDL with the LLVM or GCC backend writes a program; with the mcode backend it does not, so we write a small script instead
  [ -x "$1/tb" ] || { printf '#!/bin/sh\nexec ghdl -r %s tb_z80_bus_interface "$@"\n' "$O" > "$1/tb"; chmod +x "$1/tb"; }
}
run() {     # $1 = folder, $2 = Z80 type, $3 = speed step, $4 = timing case, $5 = longest wait, $6 = output file, $7 = shifter delay in ns
  # The time limit only stops a simulator that hangs. It must be generous: a slow PC must not change the result.
  timeout 600 "$1/tb" -gCPU_TYPE=$2 -gSPEED=$3 -gTIMING=$4 -gWAIT_MAX=$5 -gSHIFTER_NS=${7:-10} -gROM_FILE="$B/rom.txt" --ieee-asserts=disable-at-0 > "$6" 2>&1 || [ $? -ne 124 ] || echo "NO RESULT: stopped after 600 s" >> "$6"
}
short() { grep -hE 'PASSED|FAILED' "$@" | sed 's/.*note): //; s/.*error): //'; }

case "${1:-all}" in
all|speed)
  build "$B/good" fpga/rtl/z80_bus_interface.vhd
  rm -f "$B"/run_*.txt; w=40; [ "${1:-all}" = speed ] && w=6
  for c in Z84C0004:0 Z84C0008:0 Z84C0010:0 Z84C0020:0 Z84C0008:1 Z84C0010:1 Z84C0020:1 Z84C0010:2 Z84C0020:2; do
    for t in 0 1 2; do
      run "$B/good" ${c%:*} ${c#*:} $t $w "$B/run_${c%:*}_${c#*:}_$t.txt" &
    done
  done
  wait
  short "$B"/run_*.txt || true
  n=$(grep -lE 'note\): PASSED' "$B"/run_*.txt | wc -l)
  echo "$n of 27 runs passed"
  [ "$n" -eq 27 ] ;;
sweep)
  build "$B/good" fpga/rtl/z80_bus_interface.vhd
  rm -f "$B"/sweep_*.txt
  for c in Z84C0004:0 Z84C0008:0 Z84C0020:0 Z84C0008:1 Z84C0010:1 Z84C0020:1 Z84C0010:2 Z84C0020:2 Z84C0010:0; do
    ( for w in 1 7 13; do for t in 10 20 30 40 50 60 70 80 90 100; do
        run "$B/good" ${c%:*} ${c#*:} $t 40 "$B/sweep_${c%:*}_${c#*:}_${t}_$w.txt" $w
      done; done ) &
  done
  wait
  n=$(grep -lE 'note\): PASSED' "$B"/sweep_*.txt | wc -l)
  grep -L 'note): PASSED' "$B"/sweep_*.txt || true
  echo "$n of 270 runs passed"
  [ "$n" -eq 270 ] ;;
mutants)
  python3 fpga/sim/mutate.py fpga/rtl/z80_bus_interface.vhd "$B"
  rm -f "$B"/caught_*.txt
  for q in "$B"/mutant_*.vhd; do
    n=$(basename "$q" .vhd)
    ( build "$B/$n" "$q" > "$B/$n.log" 2>&1
      for c in Z84C0004:0:1 Z84C0010:2:1 Z84C0010:2:2 Z84C0020:2:0; do
        IFS=: read cpu s t <<EOT
$c
EOT
        run "$B/$n" $cpu $s $t 40 "$B/caught_${n}_${cpu}_$t.txt"
      done ) &
  done
  ( build "$B/good" fpga/rtl/z80_bus_interface.vhd; run "$B/good" Z84C0004 0 1 80 "$B/caught_waiting.txt" ) &
  wait
  survived=0
  for q in "$B"/mutant_*.vhd; do
    n=$(basename "$q" .vhd)
    if grep -qE 'FAILED|failure' "$B"/caught_${n}_*.txt; then echo "caught:   ${n#mutant_}"
    elif [ "$(grep -lE 'note\): PASSED' "$B"/caught_${n}_*.txt | wc -l)" -ne 4 ]; then echo "NO RESULT: ${n#mutant_} (a run did not finish, see $B/caught_${n}_*.txt)"; survived=1
    else echo "SURVIVED: ${n#mutant_}"; survived=1; fi
  done
  # Memory wait of up to 2000 ns instead of 1000 ns: the clock then stops too long for NMOS types, and this must be noticed.
  if grep -q 'Clock stopped for more than 2000 ns' "$B/caught_waiting.txt"; then echo "caught:   wait time too long"
  elif ! grep -qE 'PASSED|FAILED' "$B/caught_waiting.txt"; then echo "NO RESULT: wait time too long"; survived=1
  else echo "SURVIVED: wait time too long"; survived=1; fi
  [ $survived -eq 0 ] && echo "All 17 faults were caught" ;;
wave)
  build "$B/good" fpga/rtl/z80_bus_interface.vhd
  "$B/good/tb" -gCPU_TYPE=${CPU_TYPE:-Z84C0008} -gSPEED=${SPEED:-0} -gTIMING=1 -gROM_FILE="$B/rom.txt" --ieee-asserts=disable-at-0 \
    --stop-time=${STOP:-120us} --wave="$B/interface.ghw" --vcd="$B/interface.vcd" 2>&1 | grep -v 'simulation stopped' || true
  echo "Waveform: $B/interface.ghw   (open with: gtkwave $B/interface.ghw)" ;;
*) sed -n '3,9p' "$0"; exit 2 ;;
esac
