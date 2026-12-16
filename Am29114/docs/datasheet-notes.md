# Am29114: datasheet readings

Sources (in this folder):

- `Am29114_datasheet.pdf`: the June 1986 advance information, 10 pages,
  scanned without a text layer. It covers the block diagram, the pins, the
  functional description, Table 1 (instructions) with its notes, and the
  cascade figures 1-4. It has no logic diagrams, function tables beyond
  Table 1, switching characteristics or timing.
- `Am29114_1985-advance-info.pdf`: the one-page 1985 preview (BIP85 6-18),
  with the same block diagram.

Checked later: the December 1987 Rev C preliminary sheet (20 pages, AMD
publication 05190, `Am29114_1987-revC.pdf` in this folder).
Its text and Table 1 match the 1986 sheet; it adds switching
characteristics, which give the D-bus RESET gating below and support the
CASOUT1 reading.

Pages were read as 130-300 dpi renderings. Where the sheet is silent, the
reading below is the simplest one consistent with the text. Each is listed
in [../../docs/open-issues.md](../../docs/open-issues.md).

## Interrupt latches and register

- **Pulse mode (IM LOW).** Per the text, LOW pulses set S-R latches. Each
  latch sets its interrupt register flip-flop at the next clock, and the
  flip-flop's output clears the latch. A request then stays in the register
  until it is acknowledged or cleared by an instruction. The replica makes
  the latch set-dominant: a line held LOW keeps it set.
- **Level mode (IM HIGH).** The latches are transparent, and the register
  holds a request "only as long as the INT line is held LOW". The register
  loads the lines each clock (it does not hold its own bits). An
  instruction or acknowledge can still change a bit for one cycle.
- **RESET** clears the latches as well as the registers. The latches are
  cleared while RESET is HIGH (the sheet says "on the next active clock
  edge"; a latch has no clock). A line held LOW during RESET wins. The 1987
  sheet repeats that wording and gives RESET setup and hold times to CP.
  Its tINT1, "Required Interrupt LOW Time to Guarantee Automatic Clearing
  of Interrupt Reg." (pulse mode, at most 2 TCP), fits a set-dominant
  latch: a line still LOW after that keeps the request alive.
- **RESET and the D bus.** The 1987 sheet times "RESET Enable D0-7" and
  "RESET Disable D0-7" (27 ns), and its block diagram draws RESET into the
  instruction decode. The replica turns the D driver off while RESET is
  HIGH, even for a read instruction.
- **CASOUT1** is "Forced HIGH if any bit in the in-service register is set
  or if CASIN1 is HIGH". The 1987 sheet gives a direct "Delay from CASIN1
  to CASOUT1" (15 ns) and "Delay from CP to CASOUT1" (23 ns), with no
  post-delay variants, so the replica uses the live CASIN1 and in-service
  register in both modes.
- **MCLR** clears the interrupt, in-service and mask registers, like RESET,
  but not the latches (an instruction-driven latch clear would be a glitch
  hazard, and the sheet does not say). Both beat everything else in the
  same cycle.

## Order of the same-cycle effects

Interrupt register, in order:

1. The latched requests are added (pulse mode) or loaded (level mode).
2. CCIR clears its bit.
3. BSIR, BCIR or LDIR apply.
4. The acknowledge clears its bit (note 6: the acknowledge wins).

In-service register, in order:

1. CHSR clears its bit.
2. The acknowledge sets its bit.
3. BSSR, BCSR or LDSR apply (note 5: the instruction wins).

## Comparator and the in-service level

"Requests having a lower or equal priority to the highest priority bit in
the in-service register are disallowed", so a request passes when V > S, or
when nothing is in service. That needs a flag for an empty in-service
register, which the block diagram's 3-bit S does not show. The replica
keeps this flag next to S and delays it with S in post-delay mode.

The comparator uses the live priority encoder output, not the vector output
register. The vector register loads the encoder output on every clock and
is what V and the acknowledge use, as the sheet says.

## Post-delay mode (PD)

"High level causes CASIN1 input and prioritized output of in-service
register to be delayed by one clock cycle." The delay register holds the
in-service encoder output (and the empty flag) from the previous clock, and
a second flip-flop holds CASIN1. With PD HIGH, the comparator, MINTR, CHSR
and CCIR use the delayed values (notes 1 and 2). CASOUT1 uses the live
values, so each chip in a chain does its own delay.

## Vector enable and acknowledge

- The VEN flip-flop sets (VEN LOW) on every clock where an unmasked request
  is in the interrupt register and CASIN2 is LOW. Otherwise it clears.
- The acknowledge is MINTA LOW with VEN LOW. It acts on the vector output
  register: the bit leaves IR and enters the in-service register, and V is
  driven while it lasts.
- MINTR is forced HIGH while MINTA is LOW.

## D bus

RDMK, RDSR and RDIR drive the D bus (Table 1 says "from D-Bus" for the reads
too, a typo). The bus is split into D_in / D_out / D_oe.

## Cascade (selftest)

`tools/am29114_model.py selftest` first runs directed checks of each
instruction and of notes 5 and 6. It then wires two chips as in Figure 2:

- The upper chip's CASOUT1/2 drive the lower chip's CASIN1/2.
- MINTR is wire-ORed, and MINTA and the instruction are shared.

It drives random pulses on 16 lines, mask loads, acknowledges after each
MINTR and CHSRs. Every cycle it checks MINTR against an abstract 16-level
system, and it checks every acknowledged vector: one chip drives V, with the
highest request pending at the MINTR cycle.

## Test results

- `make`: lint, the selftest (0 errors, 2107 acknowledges), and 50000
  random cycles of RTL against the model with 0 mismatches. The stimulus
  includes pulses shorter than a cycle.
- `make synth` (ECP5): 341 LUT4 and 33 flip-flops. The 8 latches map into
  LUTs.
- `make logisim`: 3000 cycles (12002 vector rows), 0 failures.
