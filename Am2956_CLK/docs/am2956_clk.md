# Am2956_CLK: clocked Am2956

The [Am2956](../../Am2956/docs/am2956.md) with its latches as flip-flops on a new CLK
pin: they load D at CLK's rising edge while G is HIGH
(`../Am2956_CLK/rtl/am2956_clk_register.v`). One clock, no latches. The
outputs are the Am2956's.

| File | Contents |
|---|---|
| `rtl/am2956_clk.v` | Top |
| `rtl/am2956_clk_register.v` | Register |
| `../Am2956/rtl/am2956_output.v` | Three-state outputs |
| `../Am2956/tools/am2956_model.py` | Family model (`check ... 2956 clk`) |
| `logisim/am2956_clk.circ`, `tools/am2956_clk_logisim.py` | Logisim Evolution circuit; `make logisim` |
