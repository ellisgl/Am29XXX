# Am2906_CLK: clocked Am2906

The [Am2906](../../Am2906/docs/am2906.md) with its receiver latches as
flip-flops on DRCP (`../Am2905_CLK/rtl/am2905_clk_receiver_register.v`). They
load the bus at DRCP's rising edge while RLE is LOW, with the driver register's
value before that edge. One clock, no latches. Everything else is the Am2906's
RTL and pins.

The difference from the latch part: the receiver no longer follows the bus
between DRCP edges, so a value on the bus is seen at the next edge.

| File | Contents |
|---|---|
| `rtl/am2906_clk.v` | Top |
| `../Am2905_CLK/rtl/am2905_clk_receiver_register.v` | Receiver register |
| `../Am2905/tools/am2905_model.py` | Family model (`check ... 2906 clk`) |
| `logisim/am2906_clk.circ`, `tools/am2906_clk_logisim.py` | Logisim Evolution circuit; `make logisim` |
