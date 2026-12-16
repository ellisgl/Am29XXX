# Am29540: datasheet readings

Source: `Am29540_1985-databook.pdf` (BIP85 7-71 to 7-95), with a text layer.
The block diagram is too rough a scan to read. The address sequences are
given only as Figure 4 (an 8-point sequence) and sixteen 16-point flow
graphs (pp. 7-83 to 7-95), each with the AS codes of its butterfly's
addresses.

## How the address rules were found

Each flow graph shows which rows a butterfly joins in each column and the
twiddle on its lines. From these, one rule per family fits all of them:

- The span (the distance between a butterfly's inputs) shrinks column by
  column (N/R, N/R^2, ...) for normally ordered input (PSD HIGH) and grows
  (1, R, R^2, ...) for pre-scrambled input (PSD LOW), for both DIT and DIF.
- Butterflies are counted top to bottom in each column (Figure 4's order).
- The non-in-place graphs (DIF with PSD HIGH, DIT with PSD LOW, as the
  detailed description requires) use the same AS 0-3 addresses as the
  in-place graphs for the bank they read (DIF) or write (DIT). The other bank
  is always B + q·N/R (AS 4-7): it reads a butterfly's inputs N/R apart and
  writes them in order.
- The twiddles in the four in-place graph families give the four exponent
  rules in [am29540.md](am29540.md).

The model's selftest runs real FFTs (radix 2 and 4, 2 to 4096 points, every
DIT/DIF, PSD and in-place/non-in-place combination, 84 in all) using only
the addresses and coefficients the chip puts out. It compares each result
with a direct DFT. It also checks Figure 4's IT COMP and FFT COMP butterflies
and the RVI graph's addresses.

## Readings

- **Coefficient address scaling.** "Coefficient addresses are
  left-justified: A15 is the MSB for Radix-4; A14 is the MSB for Radix-2."
  The replica gives the twiddle W_N^c = e^(-j2πc/N) as c·65536/N, a
  fraction of a full turn. Radix-2 twiddles are less than half a turn
  (A15 = 0). Radix-4's 3c can reach about 3/4 of a turn and needs A15.
- **ODD/EVEN** alternates by column and is HIGH on the last column ("the
  flag will be a HIGH for the last column of butterflies"), so it is HIGH on
  columns S-1, S-3, and so on. It is KNZ/KZ while AS is 12-15.
- **IT COMP and FFT COMP** are HIGH during the last butterfly of a column
  and of the transform (Figure 4: butterflies 3, 7 and 11 of an 8-point
  transform). COUNT after the last butterfly returns to the start
  (Figure 4's COUNT arrow).
- **Offsets.** RESET clears them. RESET/LOAD loads the port. Figure 2B
  splits the offset by AS3-AS2: RVI addresses (AS 12-15) take the port into
  their own offset, every other AS into the complex-data offset. The
  replica keeps two registers and leaves the other one alone. The offset is
  OR'ed above log2 N (2N for RVI). With OE LOW the port is the chip's own
  output during RESET/LOAD ("does not automatically become high
  impedance"), and that is what is loaded.
- **Shading (AS 11)** is listed as "Const Address 1, Shading" with no further
  description in the 1985 data book. The 1986 Am29500 Family Handbook fills
  this in. Its FFT microcode equates AS 8 as "CONSTANT ADDRESS 1 FOR RADIX
  2/4 OR SHADING" and AS 11 as "INVERTED CONSTANT ADDRESS 1 FOR SHADING".
  Its article "One-chip FFT sequencer" says weighting functions are
  symmetrical, so "(N/2)+1 points are sufficient. The sequencer addresses
  such half tables by generating both x and N-x". The weighting pass is run
  as a radix-2 DIF first column, where butterfly k reads points k and
  k + N/2 and AS 8 gives k. The replica therefore gives 8000h minus the AS 8
  address for AS 11: N/2 - k, the half-table entry for point k + N/2.
  Between them the two cover entries 0 to N/2, the N/2 + 1 points the
  handbook names. The selftest checks this for 16 points. The exact
  arithmetic behind "inverted" isn't printed; a one's complement would
  give N/2 - 1 - k and miss entry N/2.
- **RVI.** The single RVI flow graph (16 points, DIF, PSD LOW) shows N/4
  four-address butterflies per column, on pairs of rows A, A+1 and
  A+2^(P+1), A+2^(P+1)+1. There are log2(N)-1 columns, so a 2N-point RVI
  transform has the same butterfly count as an N-point radix-2 one, and the
  counter is shared. The graph's twiddles are W_16^(0,2,1,3), then 0 and 2,
  then 0: the exponent is rev(B>>P)·2^P, and KNZ/KZ is LOW when it is zero.
  AS 8 gives the complex twiddle for the radix-2 view, which is twice the
  RVI angle. The datasheet does not say how the coefficient ROM is
  addressed in RVI use. Running the graph's butterfly equations on a real
  spectrum did not reproduce a real inverse DFT in any ordering tried, so
  only the addresses and KNZ are checked against the graph.
- **The length or type changed mid-transform.** The datasheet does not
  define this. The replica clamps the column to the last column and masks
  the butterfly to the column size, so the state always stays defined.

Both set-up latches are level sensitive, so there is an
[Am29540_CLK](../../Am29540_CLK/docs/am29540_clk.md) with them as
flip-flops.

## Test results

- `make`: lint, the selftest, then 50000 random lines (counter instructions,
  AS, lengths, types and offsets) against the model: 0 mismatches.
- `make synth` (ECP5): 1424 LUT4, 59 CCU2C, 48 flip-flops and 7 latch bits.
- `make logisim`: 3000 lines (12000 vector rows), 0 failures.
