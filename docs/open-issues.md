# Open issues

Readings of unclear datasheet spots that we want to come back to. Each
chip's `docs/datasheet-notes.md` has the full reasoning; this list is the
short version. Add to it when a chip leaves a guess behind.

## Am29323

1. **ACC1 ACC0 = 10 (INVALID)** is decoded as PASS (ACC0 = accumulate,
   ACC1 = shift). The real part's behaviour is unknown.
2. **Rounding position**: RND adds 2^31 whatever FA is, the literal
   reading of "a 1 is added to the most significant of the lower 32 bits".
   With FA = 0 (upper word = product bits 62..31) that adds an LSB to the
   upper word instead of rounding it. Maybe the chip rounds at 2^30 when
   FA = 0.
3. **OE and PP**: OE is described for the P port only. The replica lets OE
   disable PP as well as P.
4. **Hard error detector**: HDERR is combinational, and it compares P and PP
   only while those ports are enabled (PRERR always). Nothing in the
   datasheet says whether it is registered or how disabled ports are
   treated.

## Am29203

1. **Table 5 Note 9 misprint**: the decimal-generate equation is printed
   with a factor (G0' + G1'). That makes 3 + 3 carry and 5 + 5 not, so the
   replica reads it as (G0' + G2'). Can a second printing confirm this?
2. **BCD results for non-BCD operands**: Note 6 says "undefined". The
   replica's digit correction (+6 on decimal carry, -6 on borrow) gives
   some value; the chip's may differ.
3. **I4..I0 = 10000 with I8..I5 other than 1 or 9**: Table 2 calls it a
   special function, but Table 4 defines only codes 1 and 9. The replica runs
   it as F = LOW (Table 2 row 8), as the Am2903 does.
4. **SIO3 "0"** for BCD add and subtract is read as driven LOW.
5. **Z while OEY is HIGH**: read as released in every function, including
   the special functions that pass a bit between slices on Z.

## Am29334

1. **Both sides writing the same byte** is "undefined" on the chip. The
   replica (and Am29334_CLK) let side B win.
2. **Address/enable race**: the chip is "designed so that there is no race
   condition between the write address and the write enable". The
   latch-based replica needs the byte enables released before WEC switches
   the address back to the read address. The exact internal mechanism is
   not described.

## Am29338

1. **BSW (Table 3) with fewer than four bytes**: read as "swap first, then
   queue the low n bytes" (stored byte i = input byte i XOR BSW). The
   datasheet shows only the four-byte case.
2. **POS and the flags**: the dequeue pointer is displaced by POS (Figure 2),
   so the replica's flags on a POS ≠ 0 chip are relative to the displaced
   pointer. Use the POS 0 chip's flags in a cascade.
3. **CNT is 7 bits**, so 128 bytes reads as 0 (FULL is HIGH).
4. **PDERR / PYERR gating**: PDERR is not gated by QEN or QCLK; PYERR checks
   all four Y bytes and is not gated by OE.
5. **"The RAM is flushed" on RESET**: read as the queue being emptied (the
   RAM contents are kept, as Figure 7's "?" bytes suggest).
6. **Overflow and underflow**: not defined. The replica just moves the
   pointers.

## Am29337

1. **Most-significant-first cascading**: the datasheet says the comparison
   can also start from the most significant slice, but a carry chain only
   gives a full-word comparison from the least significant end. It is not
   clear what that mode computes; the replica's slices just follow Table 1.
2. **ENL / ENU polarity**: read as active HIGH (no overbar in the text, no
   bubble in the block diagram).

## Am29C660

1. **Per-slice behaviour in the 64-bit configuration**: the datasheet gives
   no per-slice tables. The replica puts the odd-parity inversion in the
   upper slice, and has the upper slice always take its check bit input
   from its Check Bit Input Latch (the lower slice's SC), in every mode
   including the diagnostic ones. The 64-bit results don't depend on this;
   only the lower slice's partial SC does.
2. **Lower slice correction path**: read as the CB pins feeding the
   bit-in-error decode directly (decode MUX in the block diagram), so
   LE_IN must be LOW while the upper syndrome is on those pins.
   **Resolved:** the equivalent IDT49C460 (1990 IDT Logic Data Book, section 5.11; pin-for-pin the same 68-pin layout and Diagnostic Latch coding as the Am29C660) says "The MUX shown on the functional
   block diagram is used to select the CB0-7 pins as the syndrome bits",
   draws CB0-7 straight into that MUX, and times corrected data as
   "(CB TO DATA, CODE 10 10)". (GitHub #21)
3. **DIAG MODE 11 with GENERATE LOW**: read as Pass-Thru / Initialize with
   the Data Output Latch holding (Table 3 lists only "1 or ↓").
4. **ERROR / MULT ERROR in Diagnostic Generate**: Table 3 shows "—"; read as
   HIGH. **Resolved:** the IDT49C460's Table 3 gives "High" for Diagnostic
   Generate, and its pin text says both are "forced HIGH in the Generate
   Mode". (GitHub #23)
5. **CODE ID 01 read from the Diagnostic Latch** in Internal Control: read as
   00.
6. **Initialize**: read as clearing the Data Input Latch (level), as on the
   Am2960. **Resolved:** the IDT49C460: "Initialize. The Data Input Latch
   outputs are forced to zeros and latched upon removal of Initialize
   Mode", with LE_IN LOW (Table 3 note 3). (GitHub #25)

## Am29331

1. **Hold timing**: "enters the hold mode after the current cycle" is read
   as: the outputs turn off while HOLD is HIGH, and an edge with HOLD HIGH
   changes nothing, reset included ("works independently of the reset").
2. **ERROR** is read as combinational, comparing every output group the chip
   would drive with its pin, in master and slave mode alike. The datasheet
   gives no timing or per-pin list.
3. **Interrupt cycle**: the interrupted instruction's stack and counter
   effects are read as taking place. Only its next address is diverted, to
   the return address register. **Resolved:** the 1988 Am29300
   Demonstration System Application Note (section 5, Trap Logic) drives FC
   and CIN on a trap because INTR alone does not stop the instruction:
   "This causes the sequencer to ignore the instruction being trapped and to
   perform a continue instruction instead, which changes no state in the
   sequencer. The CIN* signal's being high causes the trapped instruction
   address to not be incremented. Therefore, the trapped instruction's
   address will be loaded into the sequencer interrupt return address
   register." The data book's trap text says the same. (GitHub #28)
4. **DJNCC_M** (page 3-20) says "ELSE CONTINUE" without the decrement; read
   as a typo for Table 1's C <- C-1.
5. **Reset** is read as leaving the counter and R unchanged and loading 0
   into AR and the return address register. The same application note
   forces CIN HIGH during reset "so that the first microcode instruction
   executed after reset will be at address zero rather than one", which
   would only matter if AR took Y + CIN at a reset edge. The data book says
   the reset selects address 0 at the address multiplexer and AR loads from
   it, so the replica is unchanged; the note is recorded under GitHub #30.
6. **Stack overflow** is modelled as a TOS register plus 32 words, item k in
   word k mod 32: what "the item at the bottom of the stack is overwritten"
   implies, but the internal organisation isn't given.

## Am29332

1. **Unsigned divide quotient bit.** The manual gives the UDIVSTEP and
   UDIVLAST quotient bit as built from M, S and C, but doesn't say which
   cycle's M and S. Read as /(S xor M xor C), with the S and M held at the
   start of the step: the sign of the (w+1)-bit partial remainder. This is
   the only reading tried that reproduces the Appendix B example.
2. **M/m polarity.** The pin description says HIGH selects MCin and MLINK,
   but the MPDIV step notes read the other way round. The pin description
   is used.
3. **Nibble carries.** Appendix A's examples don't cover a digit sum of
   exactly 9 with a carry from the nibble below. Read as a decimal carry
   when there is no binary carry in. Carries and borrows are formed over all
   32 bits, including above the selected width (the manual calls those
   undefined).
4. **EXTBIT-STAT** reads the status with the computed bits 13-15. Z and L
   are read as updated as for EXTBIT.
5. **MSERR** is read as combinational, comparing every driven group. The
   data book gives no per-pin list or timing.
6. **Power-up state** isn't given, and the chip has no reset pin. The test
   starts with Q and status at zero.

## Am29325

1. **Flag register enable.** The data book says the flags are stored on the
   rising CLK edge, without naming an enable. Read as loading together with
   register F (ENF), so the flags always describe F. The 1988 Am29300
   Demonstration System Application Note agrees that the flags follow F:
   "If the FPP "F" register is made transparent, the status flag register is
   also transparent. If the F register is clocked, so is the status
   register." It does not say whether ENF gates them. (GitHub #38)
2. **NAN polarity.** Figure 7 and the examples make bit 22 HIGH signalling.
   That is the reverse of the final IEEE 754, which this chip predates.
   Example 2 calls 7FC22222 "quiet" although its bit 22 is HIGH. The
   result there doesn't depend on it.
3. **FP-TO-INT of a NAN** (Table 4 note 2) is read as the input NAN made
   quiet, with INVALID and NAN set.
4. **Transparent registers with I4 or I3 HIGH** are forbidden by the data
   book. The RTL reads the R bus while R is transparent, and register F's
   stored value for I3.
5. **I/O-mode details.** The data book doesn't say:
   - whether the falling-edge holding registers obey ENR/ENS (read as: no);
   - which pins carry the LSB half in 16-bit mode (read as R0-R15/S0-S15);
   - which pins carry S in single-bus mode (read as S0-S31).

   The test wires the halves and buses in parallel, as the data book
   requires, so these choices aren't observable there.
6. **Underflow** is judged after rounding to 24 bits with an unbounded
   exponent (Appendix A, "after rounding").
7. **Projective infinities:** inf + finite is read as the infinity with its
   own sign.
8. **Table D3** (conversion flags) is garbled in the scan. The text of the
   conversion section is used instead.

## Am29327

The Am29C327 sheet is "Advance Information" and leaves much unsaid. Each
reading below is in the model and the RTL; see
`Am29327/docs/datasheet-notes.md`.

1. **Reciprocal seed.** No algorithm or accuracy is given, only the
   Newton-Raphson iteration counts (5 SP, 6 DP). Read as 0.75 x 2^-e,
   which those counts make converge. The Am29027 (the 29K version of this
   ALU, 1990 29K Family Data Book) adds only that the seed "comprises an
   accurate sign, a fully-accurate exponent and a mantissa that is accurate
   to only one place". (GitHub #46)
2. **NAN results.** The invalid-result NAN and NAN propagation are not
   given. Read as the default quiet NAN (7FC00000 / 7FF8000000000000) and
   the first NAN of P, Q, T made quiet. Signalling NANs are read with the
   fraction MSB LOW (the Am29325 used the opposite). The Am29027's Appendix A
   confirms the polarity: "A signaling NaN has the MSB of its fraction set
   to 0 ... A quiet NaN has the MSB of its fraction set to 1." The default
   NAN and propagation are still not given. (GitHub #47)
3. **Shifts.** Neither the shift direction encoding in Q nor the half the
   funnel shift returns is given. Read as: Q positive shifts left,
   negative right, clamped to the width. **Resolved (replica changed):** the
   Am29027 data sheet gives the same opcodes (10011, 10100, 10101) with:
   "A two's-complement shift length in the range -64 to +63
   (double-precision) or -32 to +31 (single-precision) is extracted from
   the LSBs of the operand Q. The operand P is logically right-shifted by
   the number of places specified by the shift length. A negative shift
   length therefore produces a left-shift." The funnel shift forms "the
   arrangement P-T-P, with the 32-bit or 64-bit result field initially
   aligned with the T-operand". The replica now does this. (GitHub #48)
4. **Integer multiply MSBs.** Whether the upper half is rounded (by RM) or
   truncated, and when V is set, is not given. Read as rounded, V when the
   result doesn't fit the signed/unsigned width.
5. **Multiply-accumulate rounding.** Read as fused (one rounding), from
   Figures 2-3.
6. **Pipelined MAC.** Figure 2 adds T after the pipeline register. Read as
   T selected in the next cycle with the MAC's own TSEL. The structural
   hazard of a non-MAC right after a MAC is modelled, not avoided.
7. **Storage controls when pipelined.** ENF, ENRF, RFSEL and FSEL are read
   as acting when the result emerges; S/DF as travelling with the
   instruction.
8. **SLAVE polarity.** The pin description says LOW is slave mode; the
   Master/Slave section says LOW selects the master. The pin description is
   used. The Am29027 sheet: "A logic Low selects Slave mode; in this mode all
   outputs except MSERR assume a high-impedance state". (GitHub #53)
9. **MSERR.** The comparison timing and which outputs are compared when
   disabled are not given. Read as combinational, for each group whose
   OEF/OES is LOW.
10. **IBM masks.** "Certain operations" for M8 and M9 is not defined. M8 is
    read as applying to exact-zero sums; M9 to every IBM result. IBM
    overflow without saturation is read as wrapping the exponent. The
    Am29027 lists them: BS (= M8) for F' = P' + T' and COMPARE P, T; BU
    (= M9) for F' = P' + T', F' = P' x Q', COMPARE, F' = (P' x Q') + T',
    the two format conversions and scale T to floating-point. The M8 reading
    matches. M9 differs only for MOVE-like operations on an unnormalized
    IBM input; the replica is unchanged. (GitHub #55)
11. **Operand placement.** Where a single-precision operand sits in the
    64-bit registers, and where a single-precision result goes in F, is not
    given. Read as the MSW, and both halves of F.
12. **Temporary registers.** One R-temp/S-temp pair is clocked on either
    edge depending on the input mode. Built as two pairs, so changing the
    input mode between the two halves of a load is not faithful.
13. **Trap wrap range.** If the wrapped exponent still doesn't fit (mixed
    precisions), the field is masked. The Am29027's Appendix C example
    (52B123456789ABCD to single with traps, round to nearest, gives
    75891A2B with V and X) is now in the selftest and passes; it doesn't
    reach the masking case. (GitHub #58)
14. **Undefined opcodes and RM 11x** are read as a zero result with no
    flags, and rounding toward zero. The Am29027 calls RMS 11X an "Illegal
    value", so there is no defined behaviour to match. (GitHub #59)
15. **Round to integral** of a double operand into a single result is read
    as rounding twice (to an integer, then to the precision).
16. **Max/min flags.** W is read as "T's side chosen"; the Am29027 confirms
    "A logic High indicates that operand T is reported as the result, a
    logic Low operand P"; the rounding flags
    of a precision change are not reported (Table 6 has no column for
    them).

## Am29114

The 1986 sheet is advance information without logic diagrams; see
`Am29114/docs/datasheet-notes.md`.

1. **Level mode** loads the interrupt register from the lines each clock
   (no hold), so an acknowledged level request reappears in IR next cycle
   (it is then blocked by its in-service bit).
2. **RESET and the latches**: cleared while RESET is HIGH, not on a clock
   edge; a line held LOW wins. **MCLR** does not clear the latches. The
   December 1987 Rev C sheet repeats "cleared on the next active clock
   edge" for the latches too; it adds only RESET setup/hold times to CP.
   (GitHub #63)
3. **Empty in-service register**: a hidden flag next to S lets any request
   pass when nothing is in service. The sheet's 3-bit S cannot say this.
4. **Same-cycle order**: CCIR, then BSIR/BCIR/LDIR, then the acknowledge
   on IR. CHSR, then the acknowledge, then BSSR/BCSR/LDSR on IS. Only the
   instruction-vs-acknowledge order is given (notes 5, 6).
5. **CASOUT1** uses the live CASIN1 and in-service register, even in
   post-delay mode. Supported by the December 1987 Rev C sheet's switching
   table: "Delay from CASIN1 to CASOUT1" 15 ns and "Delay from CP to
   CASOUT1" 23 ns, with no post-delay variants. (GitHub #66)

## Am29516 / Am29517

1. **Rounding with FA LOW.** RND "adds a binary one to the most significant
   bit of the LSP". With FA LOW, that bit is the replicated sign. The replica
   rounds the MSP, adding at product bit 14. The chip may add at bit 15 of
   the unshifted product instead (the same question as the Am29323's item 2).
   **Resolved:** the Cypress 1988 CMOS Data Book, CY7C516/CY7C517 ("pin compatible and functionally equivalent to Am29516/Am29517") says "FA = HIGH means RND adds to the 2^-15 bit
   (P15), FA = LOW means RND adds to the 2^-16 bit (P14)". In the shifted
   format P14 is 2^-16, which is unshifted product bit 14, as the replica
   does. (GitHub #67)
2. **FT** is read as a bypass mux: the product registers still load on their
   clocks while FT is HIGH.

## Am29501

1. **R/S operand tables vs the prose.** The replica follows Tables 10/11 and
   the pin description (SEIN and zero on R; MI and MIO on S). The detailed
   description swaps them. **Resolved:** the 1986 Am29500 Family
   Handbook's FFT microcode defines R.MOVE with the R field variable and S
   unused, and its MAKE.ONE step is "MOVE.CC,ZERO,A1 ; 0 +CRY= 1", so ZERO
   is an R source. Its operand list gives code 6 as SIGN.EXT and MSP and
   code 7 as ZERO and LSP, and MSP is only ever used as the S operand
   ("R.ADD A1,MSP"). Its ALU codes (ADD, SUBS, MOVE, SUBR; CC, NC, FC; XOR,
   AND, INV, OR) are also the replica's. (GitHub #69)
2. **Borrow sense of COUT, P and G** in the subtractions. COUT is a borrow
   out, so slices cascade; P and G are a borrow propagate/generate.
   Table 9 does not say. The handbook's FFT board (Figure 4-1.4) joins four
   Am29501s through an Am2902 and, in single precision, forces the
   imaginary ALU's Cn+y LOW, then runs subtracts on that ALU. That only works
   if a LOW CIN is "no borrow" and P/G match COUT, as the replica reads it,
   but it is not a statement. (GitHub #70)
3. **MIO loop**: with MIO outputting the ALU and S reading MIO, the S operand
   reads the MIO pins.

## Am29540

1. **Address rules read from flow graphs.** The data book gives the
   sequences only as 16-point flow graphs. The replica's rules fit every
   graph and compute correct FFTs in all modes, but the real chip's order of
   butterflies within a column (top to bottom here) is not otherwise stated.
2. **Shading address (AS 11)** is not described. The replica gives data
   address 1 left-justified. **Resolved (replica changed):** the 1986
   Am29500 Family Handbook's FFT microcode equates AS 11 as "INVERTED
   CONSTANT ADDRESS 1 FOR SHADING" (AS 8 is "CONSTANT ADDRESS 1 FOR RADIX
   2/4 OR SHADING"), and its "One-chip FFT sequencer" article says "(N/2)+1
   points are sufficient. The sequencer addresses such half tables by
   generating both x and N-x." AS 11 now gives 8000h minus the AS 8
   address, N/2 - k for butterfly k of a DIF first column: the half-table
   entry for point k + N/2. (GitHub #73)
3. **RVI coefficients.** AS 8 gives the radix-2 twiddle, twice the angle the
   RVI graph uses; how the RVI coefficient ROM is addressed is not stated.
   The RVI butterfly equations were not reproduced numerically.
4. **Offsets per AS group (Figure 2B).** RESET/LOAD loads only the RVI or
   only the complex offset, by AS3-AS2. Whether the other one is kept or
   cleared is not stated; the replica keeps it.
5. **ODD/EVEN phase**: HIGH on the last column and alternating back from it.

## Am29520 / Am29521

1. **Output select coding** (S1 S0 = 00 B2, 01 B1, 10 A2, 11 A1) is read from
   the Figure 3 timing diagram; the data book has no table.
   **Resolved:** the CY29FCT520T sheet (Cypress 1995 High-Performance Data Book), "function, pinout, and drive
   compatible with ... AM29520", gives the same output selection mux table,
   and I=1 / I=2 as the B / A two-level pipelines, as the replica. (GitHub #77)

## Am2968

1. **Refresh counter chaining in scrubbing mode.** The replica steps the row
   counter each cycle, the column counter when the row counter wraps, and the
   bank counter when both wrap; the data book does not give the order. The
   1986 Am2968A sheet (Rev. C) is no help: its block diagram clocks all
   three counters from RASI with no carry drawn between them. Neither is
   the 1990 Rev. D. The successor Am29C668 (1990 Dynamic Memory Design Data
   Book, p. 6-241) chains them row → column → bank, as the replica does.

## Am2906 / Am2907 (and the Am2916A / Am2917A, which share their parity)

1. **Parity polarity.** The parity output tables print ODD = I0 ⊕ I1 ⊕ I2 ⊕ I3,
   but the function table gives ODD HIGH for both all-LOW and all-HIGH data
   and calls the part an odd parity generator. The replica's ODD is HIGH for
   an even number of 1s (XNOR).
   **Resolved (replica fixed):** the block diagrams of the Am2906, Am2907,
   Am2916A and Am2917A all build ODD as XNOR pairs, an XNOR of those, an
   AND-OR select on BE and a final NOR: the XOR of the four bits, as the
   parity tables print (also in the 1983 book). The replica now uses XOR.
   (GitHub #79)
2. **Am2906 parity source with BE LOW.** The function table says "parity of
   D flip-flops"; the parity table and description say the selected A or B
   inputs. The replica uses the selected inputs.
   **Resolved:** the Am2906 block diagram takes each parity tap from the
   A/B mux output, before the D flip-flop. "PD" is a misprint; the replica
   was right. (GitHub #80)

## Am2950 / Am2951 / Am2952 / Am2953

1. **Flag clear against a simultaneous set.** The flag table clears on a
   CLR rising edge with CP don't-care, and sets only with "no LOW-to-HIGH
   transition" on CLR. The replica lets a clear win over a set in the same
   step.
2. **Am2952/Am2953 flags.** Their general description repeats the Am2950's
   text about flag flip-flops and edge-sensitive clears, but their pins and
   24-pin package have none. The replica has no flags.
   **Resolved:** the CY29FCT52T (Cypress 1995 High-Performance Data Book), "function, pinout, and drive compatible
   with ... AM2952", is a 24-pin part with clock, clock enable and output
   enable per register and no flags. The flag text is a copy-paste from the
   Am2950/Am2951 sheet. (GitHub #82)
