# Glossary

| Word | Meaning |
|---|---|
| **active low** | A signal that means "yes" when it is 0. Written with a slash (/RD) or `_n` in code. |
| **bank switching** | A trick to use more memory than the processor can address: a register selects which part it currently sees. |
| **bus** | A set of wires shared by several chips. |
| **bus conflict** | Two chips drive the same wire at once, with different values. |
| **cycle** | Here: one period of the 40 MHz FPGA clock, 25 ns. |
| **DRC, ERC** | Design rule check (board: distances, widths) and electrical rule check (schematic: unconnected pins and the like). |
| **flip-flop** | A memory cell for one bit that takes over its input at a clock edge. |
| **FPGA** | *Field-programmable gate array*. A chip with thousands of simple logic blocks whose connections are loaded at power-up. |
| **GDP** | *Graphics display processor*, the EF9366. Draws lines and characters on command. |
| **hold time** | How long a signal must remain stable *after* the clock edge. |
| **level shifter** | A chip that translates between two signal voltages. |
| **metastability** | The state of a flip-flop whose input changed exactly at the clock edge: neither 0 nor 1 for a while. |
| **multiplexing** | Sending several signals one after the other over the same wire. |
| **mutant** | A copy of a design with a deliberate fault, used to test the test. |
| **NKC** | *NDR-Klein-Computer*, the computer this project is about. See the [history](history.md). |
| **NMOS, CMOS** | Two ways to build chips. NMOS Z80s (1976) need more current and may not have their clock stopped; CMOS types (Z84C…) may. |
| **port** | An address for input and output, separate from memory. The Z80 has 256 of them. |
| **posted write** | The processor hands over a value and continues before it has been stored. |
| **pull-up, pull-down** | A resistor that gives a wire a defined level while nobody drives it. |
| **refresh** | Dynamic memory loses its contents within milliseconds and must be read and rewritten regularly. |
| **ROM, RAM** | Memory with fixed contents, memory that can be written. |
| **SDRAM** | Fast dynamic memory that works with a clock. Large, but not always immediately ready. |
| **setup time** | How long a signal must be stable *before* the clock edge. |
| **synthesis** | Translating VHDL into a configuration for the FPGA. |
| **T state** | One period of the Z80 clock, 250 ns at 4 MHz. |
| **test bench** | A program that surrounds a design in simulation, feeds it and checks its reactions. |
| **VHDL** | A language to describe digital circuits. |

Some German names stay in the code because they are proper names: *Grundprogramm* (base program, the main software of the NKC), *Flomon* (floppy monitor, the boot program), *Klein* (the designer).
