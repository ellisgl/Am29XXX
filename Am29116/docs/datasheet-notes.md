# Am29116 datasheet notes and design decisions

Where the datasheet is unclear, wrong, or silent, this file records what the
replica does and why.

## Sources

| Short name | Document | Where |
|---|---|---|
| **DS-E** | Am29116 datasheet, Rev E, October 1986 (pub. 02112 E). Primary reference. | https://datasheets.chipdb.org/AMD/29116/amd-29116.pdf |
| DS-D | Am29116 datasheet, Rev D, March 1986 (order 02112D) | bitsavers.org `components/amd/Am29116/29116_dataSheet_Mar86.pdf` |
| DS-C | Am29C116 (CMOS) datasheet, March 1988. AMD calls it "functionally equivalent". | bitsavers.org `components/amd/Am29116/29C116_dataSheet_Mar88.pdf` |
| ED-1 | ED29116 "Designing with the Am29116", Lecture Vol. 1, AMD Customer Education, March 1983 | https://www.donnamaie.com/AMD_Vintage/Am29116/ED29116_vol1_sm_reduced.pdf |
| DC | AMD Am29116 disk controller application, including its AMDASM definition file and microprogram | https://www.donnamaie.com/AMD_Vintage/Am29116_Disk_Controller_sm.pdf |
| WP | WESCON 1979 paper, Harmon and Miller (pre-production) | https://www.donnamaie.com/AMD_Vintage/Am29116/WESCON%20PAPER/wescon_paper._sm_Reduced.pdf |

Page numbers below are PDF page numbers. For DS-E these match the printed
numbers.

`docs/datasheet-tables.ods` transcribes the DS-E tables involved here, with
room for corrections.

## RTL structure

The modules follow the blocks of the datasheet's Figure 1. Everything except
the data latch is in `rtl/am29116_core.v`, which the Am29117 shares
(`../Am29117`): the two chips differ only in where the data latch reads from.
`rtl/am29116.v` is the core plus the Y-bus data latch (`rtl/am29116_dle.v`).

## Decisions

### 1. EXNOR updates N (the DS-E table says N = 0)

- **DS-E p13** (also DS-D, DS-C): the Y-bus and status table gives EXNOR as
  OVR 0, **N 0**, C 0, Z U. Every other logic op has N = U.
- **DS-E p12** text: "only the N and Z bits are affected by the logical
  functions performed."
- **ED-1 p51**: "For logic instructions: N and Z status are updated."

**Decision:** EXNOR updates N like the other logic ops. The table entry is
taken to be a misprint that carried from one datasheet to the next.

### 2. Byte-mode single-bit shifts: upper byte of Y

In byte mode the destination's upper byte is **not written** (DS-E p7; ED-1
p55-56: "Dest_i are not altered for i=8 to 15"). The value on the Y bus pins
in bits 15-8 is specified, however:

| | Y[7:0] | Y[15:8] |
|---|---|---|
| Shift up, byte (DS-E p15) | `{SRC[6:0], fill}` | Y8 <- SRC7, Yi <- SRC(i-9) for i = 9..15, giving `{SRC[6:0], SRC7}` |
| Shift down, byte (DS-E p15, ED-1 p56) | `{fill, SRC[7:1]}` | Yi <- SRC(i-7) for i = 8..14, Y15 <- fill, giving `{fill, SRC[7:1]}` |

ED-1 p55 prints shift up as Yi <- SRC(i-**8**) for i = 9..15, which would
repeat SRC7 and drop SRC0. ED-1 has other index typos on the same pages
(shift down "i=1 to 6", which should be 0 to 6).

**Decision:** follow DS-E. In byte mode the upper byte of Y is the low byte
rotated up by 1 (shift up) or a copy of the low-byte result (shift down).
This only affects what appears on the Y pins; RAM and ACC upper bytes are
never written in byte mode.

### 3. Byte-mode rotate by n: upper byte of Y

- **DS-E p18**: "Yi <- SRC(i+8) = SRC((i-n) mod 8) for i = 0 to 7". This
  could mean both bytes carry the rotated byte, or that the upper byte passes
  through.
- **ED-1 p70** (byte-mode rotate-and-merge example): the "Rotated U" line
  shows U's **upper byte unchanged**, and the Y bus upper byte is shown as
  **`xxxx xxxx` (undefined)**.

**Decision:** the upper byte of Y is undefined in byte-mode rotate
instructions. The barrel shifter passes the source's upper byte through
unchanged (`rtl/am29116_barrel_shifter.v`), which matches the "Rotated U" line in
ED-1's example and is the simplest choice. Software must not rely on Y[15:8]
in byte-mode rotates.

### 4. Byte-mode rotate N flag: printed "SRC(8-n)"

- **DS-E p18** (also DS-D, DS-C, ED-1 p66): N = SRC(15-n) in word mode,
  **SRC(8-n)** in byte mode.
- The word-mode formula is bit 15 of the result: Y15 = SRC((15-n) mod 16).
  The byte-mode equivalent, bit 7 of the result, is Y7 = SRC((7-n) mod 8),
  not SRC(8-n).
- ED-1's byte-mode example (p65, n = 3, low byte 0111 1111 -> 1111 1011)
  gives the same N either way, so it does not decide the question.

**Decision:** N is taken from bit 7 of the result in byte mode (bit 15 in
word mode). This is how the ALU sets N for every instruction, and it matches
the datasheet's own description that "N and Z are updated to correspond to
resulting byte or word" (ED-1 p66).

**If this turns out to be wrong:** the literal reading is N =
SRC((8-n) mod 8). Since result bit i is SRC((i-n) mod 8), source bit
(8-n) mod 8 always lands in result bit **0**, so the literal formula would make
N a copy of the result's LSB for every n. That is not a sign bit, which is
strong evidence that "8-n" is a misprint for "7-n". To switch anyway, override
N with result bit 0 for byte-mode rotate instructions in the decoder; the ALU
does not need to change. A hardware test settles it: n = 1, source byte
0100 0000 rotates to 1000 0000, so bit 7 gives N = 1 and the literal formula
gives N = SRC7 = 0.

### 5. Byte-mode rotate-and-merge and rotate-and-compare: upper byte of Y

- **DS-E p19, p20**: the byte-mode formulas use (RotOp)((i-n) mod 8) with no
  range on i, and the legend says i = 0 to 15 when not specified.
- **ED-1 p70**: the byte-mode merge example shows the Y upper byte as
  `xxxx xxxx`.

**Decision:** undefined, as for decision 3. The merge and compare logic is
applied to all 16 bits using the barrel shifter output (upper byte passed
through), so Y[15:8] is whatever that produces. Only the low byte is written
to the destination, and Z (compare) and N are taken from the low byte.

### 6. RSTST (Reset Status) encoding: I[12:5] = 1010 1010

- **DS-D p23 table**: RSTST printed with I[12:9] = 1011, the same as SETST.
  DS-D's own field diagram on the same page shows 1010.
- **DS-E p24** and **DS-C p25**: 1010 1010.
- **DC p34** (AMD's AMDASM definition file):
  `SETST: DEF B#011,H#BA` and `RSTST: DEF B#011,H#AA`.

**Decision:** SETST = `0 11 1011 1010 ooooo`, RSTST = `0 11 1010 1010 ooooo`.

## Other notes

- **Rotate-and-merge mask polarity.** WP p11 says a 0 in the mask selects
  the rotated U input. DS-E p19 says a 0 selects R and a 1 selects U, and its
  Figure 7 example agrees, as does ED-1 p70. WP predates production (it
  describes a 48-pin device), so the replica follows DS-E.
- **Overflow.** DS-C p14 and DS-E p13, note 4: OVR = C8 XOR C7 (byte mode),
  C16 XOR C15 (word mode), i.e. carry out of the top bit XOR carry into it.
  Implemented in `rtl/am29116_alu.v`.
- **Typos noted but harmless:** DS-E p15 prints "SHCNOV" for SHDNOV; DS-E p18's
  legend prints "U = No Change" (U means Update everywhere else).
- **Undefined test codes.** CT select codes 1100-1111 are not defined by the
  datasheet; `rtl/am29116_test_logic.v` drives CT LOW for them.

## Implementation choices (not datasheet questions)

- **Undefined instructions do nothing.** Any word not in the datasheet tables
  (26,565 of 65,536) writes nothing and leaves the status register alone; Y is
  undefined. The decoder also requires the B/W bit the tables fix: CRCF and
  CRCR only with B/W = 1; NOOP, TEST, SETST and RSTST only with B/W = 0. TEST
  codes outside the 12 listed (I0 = 1, or I[4:1] > 1011) are undefined, so CT
  then comes from T1-T4.
- **One clock edge.** Everything updates on the rising edge of CP: RAM writes,
  ACC, status, data latch hold register, instruction latch. A cycle runs from
  one rising edge to the next, matching the original's "RAM written while CP
  LOW, ACC and status loaded on LOW-to-HIGH" (Rev E p6, p8).
- **Data latch fed by the chip's own Y.** While OEy_n is LOW the latch input
  is the chip's own Y output. It is captured at the clock edge but not passed
  through combinationally, which would loop Y back into the ALU in the same
  cycle (`rtl/am29116_dle.v`).
- **Immediate instructions.** The first cycle commits nothing and its Y is
  undefined. The instruction is latched only if IEN_n is LOW in that cycle
  (Rev E p6: "IEN should be LOW for the first half of the first cycle of an
  immediate instruction").
- **CT source.** The TEST instruction selects the condition only while IEN_n
  is LOW (Rev E p6, IEN pin); otherwise T4-T1 select it. With OEt HIGH the T
  pins carry the chip's own OVR, N, C, Z, so that is what the multiplexer sees.
- **No reset.** Like the original, the chip has no reset pin. Simulation
  starts from all-zero state; on an FPGA the flip-flops power up at their
  initial values.

## Verification

`make` lints every module with Verilator, runs the unit testbenches, and runs
the whole-chip test (`make top`): `tools/am29116_model.py` is an
instruction-level model written from the datasheet tables, independent of the
RTL. It checks itself against the datasheet's worked examples (Figures 5, 7
and 9) and against the standard CRC-16/XMODEM and CRC-16/ARC check values,
then generates a random instruction stream with random control pins, and
compares every output and all internal state (RAM, ACC, status, data latch)
after every cycle. A second run executes all 65,536 instruction words once.
