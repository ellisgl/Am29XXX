# Am29705_CLK: the Am29705 on one clock

`am29705_clk` is the Am29705 two-port RAM ([../../Am29705](../../Am29705))
for synchronous FPGA designs. All the readings in
`../Am29705/docs/datasheet-notes.md` apply. The storage is its own RTL,
because every block of the Am29705 holds state.

## What changes

| | Am29705 | Am29705_CLK |
|---|---|---|
| Write | while WE1 and WE2 are LOW (level) | at the rising CLK edge while both are LOW |
| Output latches | transparent while LE is HIGH | load at the edge while LE is HIGH |
| A-LO | clears the A latch at once | clears the A register at the edge |

One CLK cycle equals one settled input state of the Am29705: after the
edge, the registers show what the latches show in that state. The Am29705's
own clocking (WE1 = LE = clock) becomes: hold WE1 LOW and LE HIGH, and
write with WE2. Each cycle then reads A and B and writes B, like an Am2901
register file with registered outputs.

The RAM maps to distributed RAM (ECP5 TRELLIS_DPR16X4), with no latches.

## Test results

- `make`: 50000 random cycles against the Am29705 model, outputs and the
  whole RAM: 0 mismatches.
- `make synth` (ECP5): 2 TRELLIS_DPR16X4, 43 LUT4 and 8 flip-flops; no
  latches.
- `make logisim`: 3000 cycles (6000 vector rows), 0 failures.
