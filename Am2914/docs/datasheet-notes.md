# Am2914: datasheet readings

Sources (in this folder):

- `Am2914_1985-databook.pdf`: the 1985 data sheet (BIP85 5-351 to 5-359).
- `Am2914_1983-databook-and-appnotes.pdf`: the 1983 data sheet, with the
  "Detailed Logic Description" and the application notes (BIP83 311-342).

The 1985 sheet gives the pins, the instruction list and the timing. The 1983
logic description gives the gates: Figure 1 (the interrupt latches), Figures
7 and 9 (the request and group logic), Table 1 (the control signals per
instruction) and Figure 11 (the function table of each control pair). The RTL
follows the 1983 description block by block.

## Pin polarity

The pin names in both sheets carry overbars that the scans render poorly.
From the 1983 text: P0-7, ID, RD, IR, GAS, GAR, GE, GS and SO are active LOW,
while PD and LB are active HIGH. In the logic drawings, bubbles on these pins
are notation for active LOW, not extra inverters.

## Control signals (Table 1, Figure 11)

`rtl/am2914_decode.v` produces the 1983 control pairs:

| Pair | Block | 00 | 01 | 10 | 11 |
|---|---|---|---|---|---|
| ABC (3 bits) | mask | 000 set, 001 clear, 010 bit clear, 011 load, 101 hold, 111 bit set | | | |
| FG | status | clear | hold | V + 1 | from S (GE LOW), else clear |
| LM | group (GS) | update | hold | ← GAR | ← GE |
| JK | clear | none | last vector | via M | all |
| DE | request enable | disable | enable | hold | hold |
| NR | vector clear enable | clear | hold | load (and the vector hold register loads) | |

The instruction-disable row (IE HIGH) holds everything, and is also the
default for each signal that an instruction does not name.

Two signals depend on the chip's state, as Table 1 shows:

- During Read Vector, F is PASS ALL: the status loads V + 1 only if the
  vector passed, and clears otherwise.
- During Clear Last Vector, K is the vector clear enable: the clear only
  happens if the last Read Vector passed.

## Read Vector with nothing pending clears the status

This follows from the reading above: F = PASS ALL = 0, so FG = 00 and the
status clears. The system software is expected to read only after IR. The
model's cascade selftest therefore reads only when IR is LOW.

## Interrupt latches

Figure 1 draws each latch as a set/reset latch. P LOW sets it. It resets
while LB is HIGH and P is HIGH (bypass: the latch follows P), or while the
bit's clear is active. INR is a register that takes the latches, less the
bits being cleared, on each rising CP edge. A request pulse between clock
edges is therefore caught.

Because the latches are level sensitive, a glitch on a clear line can drop a
pending request. In the chip, the decode is fast and the clear lines settle
before they matter. In zero-delay simulation, the order of input changes
matters, so both testbenches sequence each cycle through a safe state:

1. IE goes HIGH (no instruction, so no clears).
2. The instruction and the M, S, ID, GAR and GE inputs change.
3. IE takes its new value.
4. LB changes.
5. P changes.

The outputs are then sampled, and CP rises.

The Logisim circuit builds each latch from two cross-coupled NOR gates. Two
measures keep it from oscillating:

- The reset input also takes NOT(NOT P), so set and reset never overlap.
- The clear lines are gated by JK being non-zero, delayed through 12 buffers.
  A clear therefore starts only once its selected value has settled, and ends
  at once.

Logisim's iteration limit is raised to 20000.

## Cascade (selftest)

`tools/am2914_model.py selftest` wires three chips as the ripple cascade of
the application note. RD of chip k+1 goes to ID of chip k, and GAS of chip k
goes to GAR of chip k+1. Chip 0 has GAR tied LOW and the top chip has ID
tied HIGH. It drives random requests, reads a vector whenever IR is LOW,
checks the vector against the highest pending, unmasked, enabled request,
and clears it.

## Test results

- `make`: 50000 random cycles, RTL against the model, 0 mismatches.
- `make` also runs the model selftest: three-chip cascade, 0 errors.
- `make synth` (ECP5): 159 LUT4 and 26 flip-flops. The 8 latches map into
  LUTs, as for the Am2960.
- `make logisim`: 3000 cycles (18000 vector rows), 0 failures.
