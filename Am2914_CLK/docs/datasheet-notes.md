# Am2914_CLK: the Am2914 with clocked interrupt latches

`am2914_clk` is the Am2914 vectored priority interrupt controller
([../../Am2914](../../Am2914)) for synchronous FPGA designs. It has the same
pins and uses the same core: `../Am2914/rtl/am2914_core.v` and its block
modules. All the datasheet readings in `../Am2914/docs/datasheet-notes.md`
apply.

## What changes

On the chip, each request P sets a level-sensitive latch. The latch then
holds the request until it is cleared, even if P goes HIGH again before the
next clock edge. Here the latches are a register, CATCH, that samples on
each rising CP edge:

| | Am2914 | Am2914_CLK |
|---|---|---|
| Request seen | any time P is LOW | when P is LOW at a rising CP edge |
| LB HIGH | latches follow P | CATCH follows P at each edge |
| Clear | resets the latch while active | clears CATCH and INR at the edge |
| INR | latches & NOT CLR at each edge | same |

When P is synchronous to CP and held for at least one edge, the part matches
the Am2914 cycle for cycle. A pulse on P that starts and ends between two
edges is missed. Synchronise asynchronous requests to CP and stretch them to
a full cycle before they reach this part.

There are no latches and no combinational loops.

## Using it

Use it as the Am2914: the same instruction set, the same cascade wiring
(RD to ID, GAS to GAR) and the same open-collector outputs, which are plain
outputs here.

## Test results

- `make`: 50000 random cycles against the Am2914 model, 0 mismatches. The
  stimulus holds each P value for a whole cycle, so both parts agree.
- `make synth` (ECP5): 140 LUT4 and 34 flip-flops, no latches.
- `make logisim`: 3000 cycles (18000 vector rows), 0 failures.
