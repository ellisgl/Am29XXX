# Am2905_CLK: clocked Am2905

The [Am2905](../../Am2905/docs/am2905.md) with its receiver latches as
flip-flops on DRCP (`../Am2905_CLK/rtl/am2905_clk_receiver_register.v`). They
load the bus at DRCP's rising edge while RLE is LOW, with the driver register's
value before that edge. One clock, no latches. Everything else is the Am2905's
RTL and pins.

The difference from the latch part: the receiver no longer follows the bus
between DRCP edges, so a value on the bus is seen at the next edge.

| File | Contents |
|---|---|
| `rtl/am2905_clk.v` | Top |
| `rtl/am2905_clk_receiver_register.v` | Receiver register (shared with Am2906_CLK and Am2907_CLK) |
| `../Am2905/tools/am2905_model.py` | Family model (`check ... 2905 clk`) |
| `logisim/am2905_clk.circ`, `tools/am2905_clk_logisim.py` | Logisim Evolution circuit; `make logisim` |
