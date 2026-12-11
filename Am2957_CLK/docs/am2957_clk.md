# Am2957_CLK: clocked Am2957

The [Am2957](../../Am2957/docs/am2957.md) with its latches as flip-flops on a new CLK
pin: they load D at CLK's rising edge while G is HIGH
(`../Am2956_CLK/rtl/am2956_clk_register.v`). One clock, no latches. The
outputs are the Am2957's.

| File | Contents |
|---|---|
| `rtl/am2957_clk.v` | Top |
| `../Am2956_CLK/rtl/am2956_clk_register.v` | Register |
| `../Am2956/rtl/am2956_output.v` | Three-state outputs |
| `../Am2956/tools/am2956_model.py` | Family model (`check ... 2957 clk`) |
| `logisim/am2957_clk.circ`, `tools/am2957_clk_logisim.py` | Logisim Evolution circuit; `make logisim` |
