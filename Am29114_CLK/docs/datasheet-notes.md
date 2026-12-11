# Am29114_CLK: the Am29114 with clocked interrupt latches

`am29114_clk` is the Am29114 real-time interrupt controller
([../../Am29114](../../Am29114)) for synchronous FPGA designs. It has the same
pins and uses the same core: `../Am29114/rtl/am29114_core.v` and its block
modules. All the readings in `../Am29114/docs/datasheet-notes.md` apply.

## What changes

In pulse mode, the chip's S-R latches catch a LOW pulse on INT of any
length. Here a register, CATCH, stands in for them:

| | Am29114 | Am29114_CLK |
|---|---|---|
| Request seen | any time INT is LOW | when INT is LOW at a rising CP edge (or before it, for the interrupt register) |
| Level mode | latches transparent | same: REQ = NOT INT |
| Clear | IR bit or RESET resets the latch | IR bit or RESET masks CATCH |

When each request is held LOW across at least one rising edge, the part
matches the Am29114 cycle for cycle. A pulse that starts and ends between
two edges is missed. Synchronise asynchronous requests to CP and stretch
them to a full cycle first.

There are no latches and no combinational loops.

## Test results

- `make`: the Am29114 selftest, then 50000 random cycles against the
  Am29114 model in its clocked reading (no sub-cycle pulses), 0 mismatches.
- `make synth` (ECP5): 338 LUT4 and 41 flip-flops, no latches.
- `make logisim`: 3000 cycles (9002 vector rows), 0 failures.
