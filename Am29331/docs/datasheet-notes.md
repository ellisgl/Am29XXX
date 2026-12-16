# Am29331 replica: datasheet notes and decisions

Source: `Am29331_1988-databook.pdf` (AMD 1988 data book, pp. 3-1..3-35).
Figure 1 (detailed block diagram), Table 1, Table 2 and the test-condition
table were read from page images, because the text layer garbles them.

## Files

One module per block of Figure 1.

| File | Block |
|---|---|
| `rtl/am29331.v` | Top: pins, drivers, wiring |
| `rtl/am29331_multiway_mux.v` | Multi-way mux (D15-D4 : Mx3-Mx0, set by D1-D0) |
| `rtl/am29331_test_logic.v` | Test logic (C+Z, /C+Z, N xor V, (N xor V)+Z) |
| `rtl/am29331_test_mux.v` | Test mux (S0-S3) |
| `rtl/am29331_instr_decode.v` | Instruction decode (Tables 1 and 2, FC) |
| `rtl/am29331_address_mux.v` | Address mux (D, A, D:M, TOS, INC; 0 in reset) |
| `rtl/am29331_interrupt_logic.v` | Real-time interrupt logic (simplified block diagram) |
| `rtl/am29331_interrupt_mux.v` | Interrupt mux |
| `rtl/am29331_int_ret_addr_reg.v` | Interrupt return address register |
| `rtl/am29331_address_register.v` | Address register and incrementer |
| `rtl/am29331_counter_mux.v`, `rtl/am29331_counter.v` | Counter mux, counter |
| `rtl/am29331_stack_mux.v`, `rtl/am29331_stack.v`, `rtl/am29331_sp.v` | Stack mux, 33 x 16 stack, SP |
| `rtl/am29331_dbus_mux.v` | D-bus mux (SP or TOS) |
| `rtl/am29331_comp_reg.v`, `rtl/am29331_comparator.v` | Comparison register, comparator |
| `rtl/am29331_error_check.v` | Master/slave error check (ERROR) |
| `tb/tb_am29331.v` | One chip, pin by pin |
| `tb/tb_am29331_cascade.v` | Master/slave pair |
| `tools/am29331_model.py` | Model |

`make` runs lint, the single-chip test and the master/slave test.
`make synth` synthesizes for `FPGA ?= ecp5` and writes a timestamped log.
The chip is fully clocked, so there is no _CLK part.

## Pins

Bidirectional pins are split into `_in` (the pin as seen), `_out`, `_oe`:
D, Y, INTA (`INTA_n_*`), A-FULL (`AFULL_*`) and EQUAL (`EQUAL_*`). The
multiway inputs are one 16-bit port `M`, with set Mk in `M[4k+3:4k]`. CIN is
`CIN_n` (the incrementer adds 1 while it is LOW).

## Decisions and readings

1. **Timing.** Y is combinational from the instruction (pipelined
   microcode). At the rising CP edge the address register takes the
   interrupt mux output, so AR holds the address of the instruction being
   executed, and INC = AR + 1.
2. **Conditions.** Cond = (Test[S] OR I5) XOR I4, so class 10 is
   unconditional. The End-for forms (x3, x7, xB, xF) decrement the counter
   whatever the condition is (Table 1; page 3-19). Page 3-20's DJNCC_M text
   ("ELSE CONTINUE", no decrement) is read as a typo.
3. **Stack.** SP is a modulo-64 count of items, and TOS is item SP-1. The
   stack is a TOS register plus 32 words, with item k in word k mod 32.
   - A push onto 33 items overwrites the bottom one (page 3-9).
   - A pop from an empty stack gives an undefined value. The model treats
     it as unknown and doesn't check it.
   - Reset and Reset SP leave the contents invalid.
   - Call Coroutine (pop and push) replaces TOS. Swap writes C into TOS and
     TOS into C.
4. **D bus.** It shows SP (zero-extended) for every instruction except Pop D,
   which shows TOS. The driver is on for OED HIGH, RST HIGH, no hold and
   master mode. A Pop D with the driver off still pops (page 3-9).
5. **Reset.** It overrides FC and the instruction, and Y is 0. At the edge,
   AR and the interrupt return address register take 0, SP clears and
   comparison is disabled. The counter and R keep their values. EQUAL is LOW
   and no interrupt is accepted while RST is LOW. The 1988 Am29300
   Demonstration System Application Note forces CIN HIGH during reset "so
   that the first microcode instruction executed after reset will be at
   address zero rather than one"; that would need AR to take Y + CIN at a
   reset edge, which the data book's description doesn't give.
6. **Interrupts.** An interrupt is accepted when INTR and INTEN are HIGH,
   RST is HIGH and HOLD is LOW.
   - INTA goes LOW and the Y driver turns off. The interrupt mux passes the
     Y-bus address (from the external vector driver) to AR and the
     comparator.
   - The address mux output goes to the interrupt return address register,
     which is loaded every cycle.
   - The interrupted instruction's other effects (stack, counter) take place
     as usual. The 1988
     Am29300 Demonstration System Application Note confirms it: a trap must
     drive FC and CIN to make the sequencer "ignore the instruction being
     trapped and ... perform a continue instruction instead, which changes
     no state in the sequencer".
   - In the next cycle the return address is pushed. An instruction that
     uses the stack in that cycle is undefined, so the tests avoid it.
7. **Hold.** While HOLD is HIGH, Y, INTA, A-FULL, EQUAL and D are off, and
   the clock edge changes nothing, reset included.
8. **EQUAL** is HIGH when comparison is enabled and the interrupt mux output
   equals R. **A-FULL** is HIGH for 28 <= SP <= 63, which covers underflow.
9. **ERROR (master/slave).** For each output the chip would drive (Y, D,
   and INTA/A-FULL/EQUAL), ERROR is HIGH when the pin differs from the
   chip's own value. This is combinational, in master and slave mode alike.
   A master so reports contention or a failed driver; a slave reports a
   disagreement with the master. In slave mode no outputs are driven.

## Verification

- **Model `selftest`:**
  - FOR D n / END FOR runs the body n times (n = 10, 1, and 0 meaning
    65,536);
  - call/return;
  - multiway addresses;
  - interrupt entry and RETURN;
  - stack overflow and A-FULL;
  - the derived tests.
- **`make top`:** 50,000 random lines checked pin by pin, plus AR, C, SP and
  TOS after each edge. They cover:
  - all 64 instructions, FC, CIN;
  - reset, hold and interrupts;
  - stack overflow and underflow (SP 0..63), Call Coroutine on a full
    stack;
  - SET/CLEAR and comparator hits;
  - slave mode, with the pins mostly agreeing;
  - injected bus contention on every pin group.
- **`make cascade`:** a master and slave on shared buses, 50,000 lines. Faults
  flip the slave's selected test input, and the slave then raises ERROR
  (about 1,100 times); a reset resynchronizes the two. Lines where the
  diverged slave's state is undefined are not checked.
- **Mutation pass** (scratch copy): 24 mutations, all caught. They cover:
  - test logic, the condition and FC;
  - the End-for C=1 test, End Loop and End-for pops;
  - Swap, Push C Load D, the multiway set, CIN and the A-FULL threshold;
  - stack write and read words, the reset in EQUAL, the comparator input;
  - the Y and D drivers, the interrupt push, interrupt acceptance in hold;
  - reset of the comparison enable, counter hold;
  - ERROR checks, the interrupt return address source.
- **`make synth`** (ECP5): 745 LUT4, 8 DPR16X4 (the 32 x 16 stack), 88 FFs,
  22 CCU2C.
