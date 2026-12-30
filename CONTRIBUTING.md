# Taking part

You do not have to be an expert. If a lesson confused you, that is a fault in the lesson, and we would like to know where you got stuck.

## Good first contributions

- Report an explanation that you had to read three times.
- Send a program for `examples/` that draws something nice.
- Add a mutant that survives the test bench ([exercise 8](docs/exercises.md)).
- Try an [open point](docs/open-points.md) on real hardware and tell us what happened.

## Rules

1. **Evidence.** A number from a data sheet comes with its page. An assumption is called an assumption.
2. **Tests stay honest.** Never change a test so that a fault disappears. If the test is wrong, say why.
3. **One fact in one place.** Everywhere else, link to it.
4. **Generated files** (`*.kicad_sch`, `*.kicad_pcb`, `docs/figures/*.svg`) are not edited by hand. Change the script that makes them.
5. **No material of others** such as ROMs, books or data sheets. Link to it.

## Before you open a pull request

```sh
sh fpga/sim/interface.sh && sh fpga/sim/interface.sh mutants
sh fpga/sim/system.sh test
```

GitHub runs the same checks on every pull request. If you change something in `hw/`, please also run the steps in [hw/README.md](hw/README.md).

By contributing you agree that your work is published under the licences named in the [README](README.md#licence).
