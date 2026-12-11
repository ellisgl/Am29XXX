# Am2915_CLK: clocked Am2915

The [Am2915](../../Am2915/docs/am2915.md) with its receiver latches as
flip-flops on DRCP (`../Am2905_CLK/rtl/am2905_clk_receiver_register.v`). They
load the bus at DRCP's rising edge while RLE is LOW, with the driver register's
value before that edge. One clock, no latches. Everything else is the Am2915's
RTL and pins.

The difference from the latch part: the receiver no longer follows the bus
between DRCP edges, so a value on the bus is seen at the next edge.

| File | Contents |
|---|---|
| `rtl/am2915_clk.v` | Top |
| `../Am2905_CLK/rtl/am2905_clk_receiver_register.v` | Receiver register |
| `../Am2915/tools/am2915_model.py` | Family model (`check ... 2915 clk`) |
| `logisim/am2915_clk.circ`, `tools/am2915_clk_logisim.py` | Logisim Evolution circuit; `make logisim` |
