# Am2968_CLK: clocked Am2968

The [Am2968](../../Am2968/docs/am2968.md) dynamic memory controller on one
clock, for FPGAs. The 20 input latches are registers loaded on CLK's rising
edge while LE is HIGH. The refresh counters step on the CLK edge that finds
RASI LOW after it was HIGH at the previous edge, so RASI's fall is noticed
up to one CLK later. The address mux, RAS and CAS decoders and output enable
are the Am2968's (`../Am2968/rtl/am2968_core.v`). They are still
combinational in RASI, CASI, MSEL, MC and CS, so the strobes pass straight
through.

| Port | Dir | Function |
|---|---|---|
| `CLK` | in | System clock (added) |
| others | | As the Am2968 |

| File | Contents |
|---|---|
| `rtl/am2968_clk.v` | Top |
| `rtl/am2968_clk_address_register.v` | Input registers |
| `rtl/am2968_clk_ras_edge.v` | RASI falling-edge detector |
| `rtl/am2968_clk_refresh_counter.v` | Refresh counters on CLK |
| `tools/am2968_clk_model.py` | The Am2968 model, clocked |
| `logisim/am2968_clk.circ`, `tools/am2968_clk_logisim.py` | Logisim Evolution circuit; `make logisim` |
