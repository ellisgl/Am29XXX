# Am29112 datasheet notes and design decisions

Source: `Am29112_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor Logic
and Interface databook, pp. 6-2 to 6-17). The excerpt has the architecture,
the instruction set with its flow diagrams, and the interrupt description,
but no timing tables. Its text layer loses the flow diagrams (pp. 6-8 to
6-12) and Figure 3. Those were read from the page images.

Many details are not stated: the stack pointer encoding, exact interrupt
timing, and what the four cascade lines carry. This file records the reading
the replica uses for each. The model (`tools/am29112_model.py`) follows the
same readings, so the tests check the RTL against them, not against silicon.

## Files

| File | Contents |
|---|---|
| `rtl/am29112.v` | Top: wires the blocks of Figure 3, pins |
| `rtl/am29112_adder.v` | Adder |
| `rtl/am29112_amux.v` | A multiplexer |
| `rtl/am29112_cmux.v` | C multiplexer |
| `rtl/am29112_command_register.v` | Command register |
| `rtl/am29112_condition.v` | Condition logic (Figure 4, Table 2) |
| `rtl/am29112_counter.v` | Counter and its cascade lines |
| `rtl/am29112_dwidth.v` | DWIDTH register and the displacement it selects |
| `rtl/am29112_incrementer.v` | Incrementer |
| `rtl/am29112_interrupt_logic.v` | Interrupt logic |
| `rtl/am29112_pla.v` | Instruction PLA |
| `rtl/am29112_register.v` | Eight-bit register: PC, INTVECT, INTRTN |
| `rtl/am29112_stack.v` | 33 x 8 stack |
| `rtl/am29112_stack_mux.v` | Stack multiplexer |
| `rtl/am29112_stack_pointer.v` | Stack pointer and STKERR |
| `tb/tb_am29112.v` | One chip (LSS HIGH) against the model |
| `tb/tb_am29112_cascade.v` | Two chips as a 16-bit sequencer against the 16-bit model |
| `tools/am29112_model.py` | Independent model at the address level (8 or 16 bits) |

## Readings

### Clock and reset
All state changes on the rising edge of CP. RST is sampled on that edge.
While it is HIGH the next address (CMUX) is zero. At the edge it clears SP,
the STKERR latch and the interrupt logic, sets the interrupt disable
flip-flop and sets CR to {1, LSS, 1}. The counter, DWIDTH, INTVECT and the
stack words keep their values.

### Condition (Figure 4, Table 2)
PASS = (CCEN OR NOT CC_n) XOR POL. CCEN HIGH forces the test off: POL then
gives PASS (0) or FAIL (1).

### Next address and PC
Figure 3: the incrementer reads the Y bus, not the CMUX. So PC = Y + 1.
- In the cycle that takes an interrupt vector, Y is an input, and PC =
  vector + 1.
- While HOLD is HIGH, the incrementer reads the CMUX instead and its carry in
  is 0, so PC = CMUX.

INTRTN loads the CMUX output on every edge.

### Instructions (instruction list and flow diagrams)
"PC" below is the PC register, which already points past the current
instruction. "pop" and "push" are on the internal stack.

| Op | PASS | FAIL |
|---|---|---|
| 0 JZ | Y = 0; SP = 0; interrupt logic reset (not the disable flip-flop); CR = {1, LSS, 1} | same |
| 1 | push D | CR = D[2:0] |
| 2 POP | pop; D port drives the old top | pop |
| 3 / 4 | Y = D (4 also pushes PC) | continue |
| 5 / 6 | Y = D with M in its 4 LSBs if CR(1) (6 also pushes PC) | continue |
| 7 CRTN | Y = top, pop | continue |
| 8 / 24 | push PC; load lower / upper counter from D | push PC |
| 9 / 25 | load lower / upper counter from D; push the old counter | load counter |
| 10 POPLC | pop to lower counter | same |
| 11 | SP = 0 | INTVECT = D |
| 12 RFCT | upper counter (PASS) or lower (FAIL): not zero: Y = top, decrement; zero: pop, continue | |
| 13 RPCT | upper (PASS) or lower (FAIL): not zero: Y = D, decrement; zero: continue | |
| 14 LOOP | pop, continue | Y = top |
| 15 | enable maskable interrupts | disable |
| 16 / 17 | lower / upper counter: pop, continue | not zero: Y = top; zero: Y = D, pop. Both cases decrement if not zero |
| 18 | TSTSP: if free words < D[5:0], Y = top and pop | TSTMT: Y = D if the stack is not empty |
| 19 CJDF | pop; Y = D | pop; Y = top |
| 20 CJSDF | pop and push PC (top replaced); Y = D | same, Y = top |
| 21 / 22 | Y = D + M (M ignored if CR(1) = 0) (22 also pushes PC) | continue |
| 23 CJPP | Y = D, pop | continue |
| 26 | pop to upper counter | pop to DWIDTH |
| 27 LDDW | DWIDTH = D[3:0]; push the old DWIDTH | DWIDTH = D[3:0] |
| 28-31 | Y = PC + displacement (30, 31 push PC) | continue |

- **Op 2.** The table calls it "POP; CONDITIONAL STACKOUT TO D", so the pop is
  unconditional.
- **Counters (op 16/17).** The text says the counter is decremented "if
  non-zero", in all three outcomes.
- **Displacement (op 28-31).** The low DWIDTH bits of D, zero-extended for 28
  and 30, one-extended for 29 and 31. DWIDTH above 8 counts as 8.

The flow-diagram examples are replayed in the model's selftest:
- CJMW, D = B6, M = 2 → B2;
- CJMWR → B8;
- CJR at 4C, displacement 2 → 4F; CJRN at 4B, −2 → 4A;
- a repeat loop loaded with 7 runs 8 times.

### Stack
33 words. SP counts the words held: 0 = empty, 33 = full.
- **Full.** "The stack pointer does not wrap around, and all subsequent
  pushes on the full stack write over the top-of-stack location." The
  replica keeps SP = 33, overwrites word 32 and sets the overflow error.
- **Empty.** Popping leaves SP at 0 and sets the underflow error. The top
  then reads word 0.
- **STKERR.** It is the OR of the two errors. Overflow clears on a pop,
  underflow on a push, both on RST. RSTSP and JZ clear SP but not STKERR,
  because the text names only reset, pop and push.
- **Pop and push together** (op 20). The pop happens first, then the push.

### Counters and the cascade lines
The datasheet names ACIO, PCIO, CIO and CZIO but never says what each one
carries. The replica's protocol:

| Line | Driven by | Carries |
|---|---|---|
| ACIO | LSS | carry out of the LSS adder (relative and multiway-relative branches) |
| PCIO | LSS | carry out of the LSS PC incrementer |
| CIO | LSS | LSS counter = 0 (the borrow for a 16-bit decrement) |
| CZIO | MSS | zero status of the counter the instruction tests |

- **Normal mode.** The LSS counter is the lower counter and the MSS counter
  the upper. Loads and decrements touch only the owning chip. Push counter
  pushes both chips' counters, so the stacks stay balanced ("the entire
  counter is pushed").
- **Extended mode.** One 16-bit counter: both chips load and both test the
  16-bit zero. The MSS decrements only on a borrow (CIO).
- **A lone chip** (LSS HIGH) reads CZIO_in as the zero status of the upper
  counter and of the extended-mode counter, and never decrements the upper
  counter. The datasheet says only the lower-counter instructions are
  useful there.

The MSS needs its own carry and borrow inputs; the LSS ignores them. Each
chip keeps its own CR, DWIDTH and multiway inputs (M[3:0] on the LSS). CR(0)
and CR(2) must be loaded the same in both chips, as the datasheet requires;
the cascade generator does so.

### Interrupts
- **Maskable request.** MINTR_n is sampled on the edge. MINTA_n is LOW for
  the next cycle when:
  - INTD and the disable flip-flop are both LOW;
  - JZ is not executing;
  - at least 5 stack words are free, unless CR(0) = 0.

  The disable flip-flop is taken after this cycle's ENINT/DISINT. An
  acknowledge does not itself disable interrupts.
- **Vector cycle.** With CR(2) = 1 (no postdelay) it is the MINTA cycle; with
  CR(2) = 0 it is the next one. In it Y_oe is LOW, the pipeline instruction
  still executes, its next address goes into INTRTN, and PC = vector + 1.
- **Return address.** In the next cycle INTRTN is pushed. The datasheet
  forbids stack instructions in that cycle; the replica drops the
  instruction's own stack operation.
- **Unmaskable request.** UINTR_n is sampled on the edge. In the next cycle Y
  = INTVECT, the instruction is suppressed and the disable flip-flop is set.
  If that cycle is a vector cycle, the request waits one cycle ("may be
  delayed at most one cycle"). A request held LOW repeats every cycle.
- **Forced continue.** MODE = 1x gives Y = PC with no side effects.
  Interrupts still work.

## Pins

| Original | Replica |
|---|---|
| D0-D7 (bidirectional) | `D_in`, `D_out`, `D_oe` |
| Y0-Y7 (bidirectional) | `Y_in`, `Y_out`, `Y_oe` |
| ACIO, PCIO, CIO, CZIO | `*_in`, `*_out`, `*_oe` |
| I0-I4, I5-I6 | `I[4:0]`, `MODE[1:0]` |
| CC (active LOW), CCEN, POL | `CC_n`, `CCEN`, `POL` |
| UINTR, MINTR, MINTA (active LOW) | `UINTR_n`, `MINTR_n`, `MINTA_n` |

## Tests

- **`make top`.** 50,000 cycles on one chip. CZIO_in is driven at random.
  The stimulus mixes instructions in phases (push-heavy, pop-heavy, loops,
  interrupts). It reaches thousands of acknowledges, vector cycles and
  return-address pushes (half with postdelay), several hundred unmaskable
  interrupts, and the full and empty stack. 0 mismatches.
- **`make cascade`.** 50,000 cycles of two chips against the 16-bit model.
  0 mismatches. It also fails if a cascade line has the wrong driver, or if
  the two chips disagree on SP, Y_oe, D_oe, MINTA or STKERR.
- **Planted bugs.** 16 of 16 caught:
  - the condition, postdelay, the stack-space limit (4 and 6), HOLD carry;
  - the 16-bit zero, 16-bit decrement and DWIDTH limit;
  - the TWB and CJSDF pops, unmaskable re-arm, the unmaskable disable;
  - the INTRTN push, the LDDW push value, underflow clearing, the
    overflow write address.
- **`make synth` (ECP5).** 437 LUT4, 52 FF, 33 CCU2C, 6 TRELLIS_DPR16X4,
  no latches.
