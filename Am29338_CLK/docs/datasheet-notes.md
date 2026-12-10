# Am29338_CLK: the Am29338 on one clock

`am29338_clk` is the Am29338 byte queue ([../../Am29338](../../Am29338))
for synchronous FPGA designs. It has the Am29338's pins, except that QCLK
and DQCLK become one `CLK`. The rotators, parity checks, full/empty
detectors and flag generators are the Am29338's (`../Am29338/rtl`), and all
the readings in `../Am29338/docs/datasheet-notes.md` apply.

## Files

| File | Contents |
|---|---|
| `rtl/am29338_clk.v` | Top: the Figure 1 blocks on one clock |
| `rtl/am29338_clk_queue_rotate_logic.v` | Queue rotate/swap/enable logic, synchronous clear |
| `rtl/am29338_clk_dequeue_rotate_logic.v` | Dequeue rotate logic, synchronous clear |
| `rtl/am29338_clk_memory_slice.v` | Memory slice (Figure 2) on one clock |
| `rtl/am29338_clk_pointer.v` | Queue / dequeue pointer, synchronous load of its start value |
| `rtl/am29338_clk_slice_ram.v` | 32 x 9 slice RAM, written on the edge, read asynchronously |
| `rtl/am29338_clk_byte_count.v` | Queue and dequeue count registers, synchronous clear |
| `tb/tb_am29338_clk.v` | One part against the model, one CLK edge per line |
| `tb/tb_am29338_clk_cascade.v` | Four parts cascaded horizontally (POS 0..3) |
| `tools/am29338_clk_model.py` | The Am29338 model, one CLK edge per line |

## What changes

This is the chip's synchronous mode, which horizontal cascading needs
anyway:
- QEN and DQEN enable the queue and the dequeue on the rising edge of CLK.
- The RAM is written on that edge, not while QCLK is LOW. So the new bytes
  show on Y after the edge, not during the LOW phase.
- RESET and RXMIT are sampled on the edge instead of acting as levels. They
  must be held LOW across an edge.

## Verification

- `make top`: the Am29338 test (50,000 lines, every line a CLK edge),
  checked against the Am29338 model, except for the LOW-phase sample.
- `make cascade`: four parts, POS 0..3, 50,000 lines.
- Mutation pass: shared with the Am29338 (3 mutations of the clocked
  parts: the write gating, the pointer start value, RXMIT on the count),
  all caught.
- `make synth` (ECP5): no latches; 316 LUT4, 24 DPR16X4 (the slice RAMs as
  LUT RAM), 66 FFs.
