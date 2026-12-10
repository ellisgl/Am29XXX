# Am2964 replica: datasheet notes and decisions

Source: `Am2964B-C_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor Logic
and Interface databook, pp. 4-52..4-65). The Am2964B and Am2964C are the
same function. The C uses faster internal ECL.

## Files

| File | Contents |
|---|---|
| `rtl/am2964.v` | Top: the three input latches, the refresh counter and the pins |
| `rtl/am2964_address_mux.v` | Address multiplexer |
| `rtl/am2964_cas_buffer.v` | CAS buffer |
| `rtl/am2964_core.v` | The combinational blocks wired together (shared with Am2964_CLK) |
| `rtl/am2964_latch.v` | Input latch |
| `rtl/am2964_ras_decode.v` | RAS decoder |
| `rtl/am2964_refresh_address.v` | Refresh address generator, combinational part |
| `rtl/am2964_refresh_counter.v` | Refresh counter (the state of the refresh address generator) |
| `tb/tb_am2964.v` | Pin-level test, inputs applied in phases (see below) |
| `tools/am2964_model.py` | Independent model: the four function tables as data |

## No clock

The Am2964 is asynchronous, and so is the replica:

- **Input latches.** 18 transparent latches (A0–A15, RSEL0–1), open while LE
  is HIGH. They are written as `always_latch`, so read the file as
  SystemVerilog: `iverilog -g2012`, yosys `read_verilog -sv`.
- **Refresh counter.** CLR_n LOW clears it asynchronously. It advances when a
  refresh cycle (RFSH and RASI both LOW) ends: "the LOW-to-HIGH transition
  of RFSH or RASI, whichever occurs first". In the RTL that is the rising
  edge of `RFSH_n | RASI_n`.

On ECP5 the counter becomes 8 flip-flops clocked by that OR. For FPGA
designs use `../Am2964_CLK`: the same logic (`rtl/am2964_core.v`) with
clocked input registers and a counter that samples the strobes.

The testbench applies each line in phases:
1. LE LOW;
2. A, RSEL, MSEL, CASI, TC128;
3. LE;
4. CLR_n;
5. RFSH_n and RASI_n together.

The model follows the same order.

## Pins

| Pin | Port | Notes |
|---|---|---|
| A0–A15, RSEL0–1, LE | `A`, `RSEL`, `LE` | Latched while LE is LOW |
| MSEL | `MSEL` | HIGH: row (A0–A7); LOW: column (A8–A15) |
| RFSH, RASI, CASI, CLR | `RFSH_n`, `RASI_n`, `CASI_n`, `CLR_n` | Active LOW |
| Q0–Q7 | `Q` | |
| RAS0–3, CASO, TC | `RAS_n`, `CASO_n`, `TC_n` | Active LOW |
| A15 at +12V | `TC128` | Separate input; see decision 2 |

## Decisions and readings

1. **Refresh address.** The counter table's "REFRESH COUNT" column (FFH on
   clear, "Count − 1" per cycle, TC at 00H) describes the address on Q. The
   text says the same thing in hardware terms: the counter clears to zero
   and counts, and the output multiplexer inverts it, so CLR makes all the
   outputs HIGH. After a clear the refresh walks FF, FE, …, 00. TC falls
   when 00 appears, "before address zero is refreshed" (burst refresh
   timing diagram), and stays LOW until the next advance.
2. **128-line TC.** On the real part, A15 pulled to +12V through 1 kΩ makes
   TC also fall at 80. A logic model can't see a voltage, so this is the
   input `TC128`. On a 16K-RAM board A15 is not an address bit, so its
   latched value doesn't matter.
3. **TC does not depend on RFSH.** The counter table gives TC with RFSH and
   RASI both "X".
4. **A refresh cycle's end advances the counter once**, even when RFSH and
   RASI rise together. If RFSH rises while RASI is HIGH (no RAS pulse in
   that refresh), nothing happens: the table lists the advance only with
   the other strobe LOW.
5. **No reset** apart from CLR. The testbench starts the latches and counter
   at zero.

## Verification

- **Model selftest.** Burst refresh from a clear in 256-line and 128-line
  mode. Every RAS goes LOW, CAS is inhibited, the addresses run FF…00, and
  TC falls at counts 255 (and 127). Also latching and the one-of-four RAS
  decode.
- **Simulation, 50,079 random cycles, 0 mismatches.** The stream includes
  burst refreshes, with TC LOW 191 times.
- **Planted bugs.** Six were planted and all were caught:
  - the counter advances on RASI only;
  - the 128-line TC ignores TC128;
  - CAS is not inhibited in refresh;
  - the refresh address is not inverted;
  - RSEL is not latched;
  - no RAS during refresh.
- **Synthesis (ECP5, yosys).** 47 LUT4, 4 CCU2C, 8 FF. The 18 latch bits are
  built from LUT feedback.
- No third-party Am2964 Verilog was found to compare against.
