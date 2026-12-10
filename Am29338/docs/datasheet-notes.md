# Am29338 replica: datasheet notes and decisions

Source: `Am29338_1988-databook.pdf` (AMD 1988 data book, pp. 3-115..3-138,
"Advance Information"). Figures 1 to 7 and Tables 1 to 4 were read from page
images (pp. 3-123..3-126), because the text layer garbles them.

## Files

One module per block of Figure 1 (detailed block diagram). Each memory
slice is built from the blocks of Figure 2.

| File | Contents |
|---|---|
| `rtl/am29338.v` | Top: wires the blocks of Figure 1, pins |
| `rtl/am29338_queue_rotate_logic.v` | Queue rotate/swap/enable logic (modulo-4 counter, BQ, BSW) |
| `rtl/am29338_dequeue_rotate_logic.v` | Dequeue rotate logic (modulo-4 counter, BDQ, per-slice adjust) |
| `rtl/am29338_byte_rotator.v` | Byte rotator (input and output) |
| `rtl/am29338_parity_check.v` | Parity check (D/PD and Y/PY) |
| `rtl/am29338_memory_slice.v` | Memory slice (Figure 2) |
| `rtl/am29338_pointer.v` | Queue / dequeue pointer with its increment/add (Figure 2) |
| `rtl/am29338_slice_ram.v` | 32 x 9 slice RAM, written while QCLK is LOW (Figure 2) |
| `rtl/am29338_full_empty_detector.v` | Slice full/empty detector (Figure 2) |
| `rtl/am29338_byte_count.v` | Bytes-in-queue logic (queue and dequeue count registers) |
| `rtl/am29338_full_generate.v` | Full and almost-full generate |
| `rtl/am29338_empty_generate.v` | Empty and almost-empty generate |
| `tb/tb_am29338.v` | One chip against the model, with a sample while QCLK is LOW |
| `tb/tb_am29338_cascade.v` | Four chips cascaded horizontally (POS 0..3), 128-bit Y |
| `tools/am29338_model.py` | Model: the queue as a 128-byte circular buffer |

`make` runs lint, the single-chip test and the cascade test. `make synth`
synthesizes for `FPGA ?= ecp5` and writes a timestamped log.

## Pins

- Y and PY are three-state: `Y`, `PY` and one `Y_oe`. OE only gates the
  pins.
- The chip writes the RAM while QCLK is LOW and moves its pointers on the
  rising QCLK/DQCLK edges. RESET and RXMIT act as levels. This part keeps
  all of that: the slice RAMs are level-written latches. The dequeue
  pointers' POS offsets are latches too (see `am29338_pointer.v`).
  [../Am29338_CLK](../Am29338_CLK) is the single-clock part for synchronous
  FPGA designs.
- A-FULL, A-EMPTY are `A_FULL`, `A_EMPTY`; CNT0-6 is `CNT[6:0]`.

## Decisions and readings

1. **Where bytes live.** Byte k queued since RESET is in slice k mod 4, row
   (k / 4) mod 32. Each slice's queue and dequeue pointers are 6 bits (5
   address bits and a wrap bit, Figure 2). The modulo-4 counters of the
   rotate-enable logic say which slice takes or gives the next byte.
2. **Byte swap (Table 3).** Read as stored byte i = input byte i XOR BSW
   (ABCD becomes BADC, CDAB, DCBA). The swap is applied before the bytes to
   be queued are taken from the low end. The datasheet does not show how a
   rotator also swaps, or how a swap combines with queuing fewer than four
   bytes.
3. **PDERR** checks only the bytes to be queued (the pin description), i.e.
   the swapped low n bytes. It is combinational and is not gated by QEN or
   QCLK. **PYERR** checks all four Y bytes, whatever BDQ is, and is not gated
   by OE. Parity is even over 9 bits (data and parity bit).
4. **Flags.** The slice full/empty detectors "combinationally form" the
   flags. EMPTY = every slice empty, A-EMPTY = any slice empty, FULL = every
   slice full, A-FULL = any slice full. With the round-robin slices this is
   exactly count = 0, < 4, = 128 and > 124 (fewer than four bytes of space).
   The model's selftest checks this for every pointer pair.
5. **CNT is 7 bits** (queue count minus dequeue count, modulo 128). A full
   queue of 128 bytes therefore reads CNT = 0, with FULL HIGH.
6. **POS (horizontal cascading).** Figure 2 feeds POS into the dequeue
   pointer. Read as: RESET and RXMIT set each slice's dequeue pointer to POS
   rows (4·POS bytes), so the chip at position k shows bytes 4k..4k+3
   (Figure 4). The flags come from the displaced pointers, so in a cascade
   only the POS 0 chip's flags mean "the queue". CNT comes from the count
   registers and is not displaced.
7. **POS is a strap.** It should not change while RESET or RXMIT is held
   LOW. The replica's pointer follows it anyway (the offset latch is open
   while the clear is held).
8. **RESET / RXMIT** while a clock pulses: RESET blocks the queue write and
   holds the pointers and counts at their start values. RXMIT holds only the
   dequeue side, and queuing goes on. "The RAM is flushed" is read as the
   queue being emptied (the RAM contents are kept).
9. **Overflow and underflow** (queuing into less space than BQ, or
   dequeuing more than CNT) are not defined. The generator never does
   either. Likewise RXMIT is used only while 128 or fewer bytes have been
   queued since RESET, as the pin description requires.
10. **Asynchronous mode.** QCLK and DQCLK are independent here. The
    replica's flags and CNT are exact in either mode, whereas the datasheet
    guarantees CNT only in synchronous mode.

## Verification

- `make top`: 50,000 random lines on one chip. Each line pulses QCLK and/or
  DQCLK (asynchronous mode), with BQ, BSW, BDQ up to 16, POS, RESET, RXMIT,
  OE and parity errors. The generator alternates filling and draining
  phases, so FULL, A-FULL, EMPTY and A-EMPTY are all well covered.
  Checked against the model every line: Y and PY while QCLK is LOW (the
  write shows through) and after the edges, all flags, CNT, and the whole
  RAM.
- `make cascade`: four chips with POS 0..3 on one clock (Figures 3 and 4),
  50,000 lines, the 128-bit Y and the POS 0 chip's flags and CNT against
  four model copies.
- Model `selftest`: the flag equivalence above, Figures 4, 5 (retransmit),
  6 (queuing), 7 (dequeuing) and Table 3.
- Mutation pass (scratch copy, shared with Am29338_CLK): 22 mutations
  (rotators, swap, parity enables, Tables 1 and 2 codes, per-slice dequeue
  adjust, RXMIT, POS, full/empty detection, flags, count, the write gating),
  all caught.
- `make synth` (ECP5): synthesizes, with the RAM and POS latches as on the
  chip (4,319 LUT4, 66 FFs).
