# Am2930 replica: datasheet notes and decisions

Source: `Am2930_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor Logic
and Interface databook, pp. 5-245..5-256). Table 1 (instruction set) was
read from the page image (page 6 of the PDF).

## Files

| File | Contents |
|---|---|
| `rtl/am2930.v` | Top: wires the blocks of the block diagram (also used by the Am2932) |
| `rtl/am2930_a_mux.v` | A multiplexer |
| `rtl/am2930_adder.v` | Full adder |
| `rtl/am2930_aux_register.v` | Auxiliary register R |
| `rtl/am2930_b_mux.v` | B multiplexer |
| `rtl/am2930_decoder.v` | Instruction decoder (instruction table, pp. 5-248..5-250) |
| `rtl/am2930_incrementer.v` | Incrementer |
| `rtl/am2930_pc_mux.v` | PC multiplexer |
| `rtl/am2930_pc_register.v` | Program counter register |
| `rtl/am2930_r_mux.v` | Auxiliary register input multiplexer |
| `rtl/am2930_stack.v` | 17 x 4 register stack (LIFO), words 1..17 |
| `rtl/am2930_stack_mux.v` | Stack multiplexer |
| `rtl/am2930_stack_pointer.v` | Stack pointer |
| `tb/tb_am2930.v` | `NS` slices: 1, or 4 for a 16-bit address with both carry chains rippled |
| `tools/am2930_model.py` | Independent model driven by Table 1 as data; the stack is a Python list |

`make` runs lint, the one-slice test and the four-slice cascade.
`make synth` writes a timestamped log.

## Pins

| Pin | Port | Notes |
|---|---|---|
| I0–I4 | `I[4:0]` | Instruction number 0–31 |
| CC | `CC_n` | LOW = condition met. For 16–31 with CC HIGH the chip runs FETCH PC |
| IEN | `IEN_n` | HIGH holds PC, SP and the RAM. R stays under RE. Y is unaffected |
| RE | `RE_n` | LOW loads R from D, except for instructions 8 and 9 with IEN LOW |
| OE | `OE_n` | `Y_oe = ~OE_n`, and also off during Suspend (31 with CC LOW) |
| Cn, Cn+4, G, P | `CN`, `CN4`, `G_n`, `P_n` | Full adder. G and P are active LOW, as on the pins |
| Ci, Ci+4 | `CI`, `CI4` | PC incrementer |
| EMPTY, FULL | `EMPTY_n`, `FULL_n` | Stack flags, active LOW |

To cascade, connect Cn+4 → Cn (or use an Am2902 on G/P) and Ci+4 → Ci. All
other inputs are shared. Every slice keeps its own SP, so the flags of any
slice will do.

## Decisions and readings

1. **Table 1 misprints.** Two cells contradict their own row:
   - **FRD (4):** Y is printed "P + D + Cn", but the instruction is FETCH
     R + D (and FRDR, JPRD and JSRD use R + D + Cn). The replica uses R + D + Cn.
   - **JSPD (26):** SP is printed "SP + 3". Every other jump-to-subroutine
     row, and the text ("PC is loaded into the RAM at location SP + 1, and SP
     is incremented"), says SP + 1. The replica uses SP + 1.
2. **Adder pass-through.** The datasheet says Cn "is internally inhibited
   during those instructions which do not require an addition... the data is
   passed directly through the adder". It does not say what G, P and Cn+4 do
   then. Here the adder adds the operand to zero with Cn forced LOW, so
   G = 0, P = (operand = 1111), and Cn+4 = 0. Y = "0" (RESET, JMPZ, JSBZ)
   adds zero to zero.
3. **Suspend (31, CC LOW).** The outputs go off. The adder still shows PC
   internally (as in Hold), and PC, SP and the RAM hold.
4. **Ci inhibit.** Ci is ignored in Hold (15), conditional Hold (30 with CC
   LOW) and Suspend (31 with CC LOW). Ci+4 is then 0.
5. **Stack limits.** 17 words.
   - "Internally prevented from incrementing when the stack is full and from
     decrementing when the Stack is empty. When the Stack is full, the RAM
     write circuitry is also inhibited." So an 18th push changes nothing, and
     a pop from empty changes nothing (a RETURN still jumps to S).
6. **S while empty.** S reads 0 while the stack is empty. The datasheet does
   not say what the top of an empty stack reads.
7. **FULL.** FULL is LOW "when the stack is full or when the current
   instruction being executed will fill the stack (during and after the 17th
   push)". "Will fill" is decoded from the instruction and CC, not IEN,
   because the datasheet says IEN does not affect the combinational outputs.
8. **No reset pin.** Instruction 0 (RESET) empties the stack, puts 0 on Y
   and loads PC with 0 + Ci; the RAM keeps its contents. The testbench
   starts from all-zero state.

## Verification

- **Model selftest.** Checks Table 1 against itself:
  - every conditional row's PC is Y + Ci
  - exactly the push rows write the RAM

  It also walks a full stack: 17 pushes, with FULL during the 17th, an
  ignored 18th, then 17 returns in order and EMPTY at the end.
- **Simulation.** Compared each cycle with the model, with 0 mismatches:
  - one slice, 50,000 random cycles
  - four-slice 16-bit cascade, 50,000 random cycles

  The stream drifts the stack up and down, so every depth from 0 to 17 is
  visited, with about 4,400 cycles at full.
- **Planted bugs.** Seven were planted and all were caught:
  - push past full
  - FULL without the "will fill" term
  - Cn never inhibited
  - conditional Hold increments
  - push writes the next PC
  - LOAD R gated by RE
  - CC polarity
- **Synthesis (ECP5, yosys).** 104 LUT4, 13 CCU2C, 18 FF, 2 DPR16X4,
  no latches.
- No third-party Am2930 Verilog was found to compare against.
