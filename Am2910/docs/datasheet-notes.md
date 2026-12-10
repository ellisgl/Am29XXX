# Am2910A datasheet notes and design decisions

## Sources

| Short name | Document | File |
|---|---|---|
| **DS** | Am2910A datasheet, AMD 1985 Bipolar Microprocessor Logic and Interface databook, pp. 5-166 to 5-183. | `Am2910A_1985-databook.pdf` |

Page numbers are DS's printed numbers. The Table of Instructions is on p5-170.

## Files

One module per block of the datasheet block diagram.

| File | Contents |
|---|---|
| `rtl/am2910.v` | Top: wires the blocks of the block diagram |
| `rtl/am2910_incrementer.v` | Incrementer |
| `rtl/am2910_mux.v` | Multiplexer |
| `rtl/am2910_pla.v` | Instruction PLA (Table of Instructions, p5-170) |
| `rtl/am2910_register_counter.v` | Register/counter |
| `rtl/am2910_stack.v` | Stack |
| `rtl/am2910_stack_pointer.v` | Stack pointer |
| `rtl/am2910_upc.v` | Microprogram counter register |
| `rtl/am2910_zero_detector.v` | Zero detector on the register/counter |

## Decisions

### 1. Am2910A by default; the original Am2910 by parameter

- **DS p5-166**: the Am2910A is a faster plug-in replacement for the Am2910
  "and also features a nine-word deep stack versus the five-deep stack of
  the Am2910".
- **Replica**: `am2910 #(.STACK_DEPTH(9))` is the Am2910A (default);
  `STACK_DEPTH = 5` gives the Am2910's stack. FULL goes LOW when the stack
  holds STACK_DEPTH words. Every test runs at both depths.
- No Am2910 (non-A) datasheet is in `docs/`; the replica assumes it differs
  only in stack depth, as DS states.

### 2. Timing

All state (uPC, register/counter, stack, stack pointer) changes on the rising
edge of CP, as on the original ("Triggers all internal state changes at
LOW-to-HIGH edge", DS p5-168). Y and the three enables are combinational
from the inputs and state, as on the original.

### 3. Reading an empty stack

- **DS p5-169**: "Any POPs performed while the stack is empty put undefined
  data on the F outputs and leave the stack pointer at zero"; after RESET
  "the contents of the top of stack are undefined until a PUSH occurs".
- **Replica**: with the stack empty, F reads the bottom stack word (whatever
  was last stored there). Instructions that select F (RFCT, CRTN, LOOP, TWB)
  then put that word on Y. This makes the replica deterministic, so the
  tests can compare it exactly; no correct microprogram depends on it.

### 4. Pushing onto a full stack

- **DS p5-168**: "Any further PUSHes onto a full stack overwrite information
  at the top of the stack, but leave the stack pointer unchanged."
- **Replica**: does exactly that; FULL stays LOW.

### 5. Value pushed

DS p5-171 (instruction 4): "the value pushed is always the next sequential
instruction address", i.e. the uPC register, which holds the current
address plus CI. The replica pushes uPC.

### 6. Pin conventions

- `Y` always carries the next address; drive the pins while `Y_OE`
  (= NOT `OE_n`) is HIGH.
- `PL_n`, `MAP_n`, `VECT_n`: exactly one is LOW for every instruction,
  whatever the condition (the table's ENABLE column depends only on I).
- No reset pin, as on the original. Instruction 0 (JZ) selects address 0
  and empties the stack; the register/counter and uPC have no reset.

## Verification

- `tools/am2910_model.py` is driven by the Table of Instructions transcribed
  as data; the RTL is a separate hand-written case statement. The model's
  selftest replays DS examples (CJS/CRTN return linkage, a PUSH + RFCT loop
  running N + 1 times, stack full and overwrite).
- `make top`, for stack depths 9 and 5: 50,000 random cycles in phases
  (uniform, push-heavy, counter loops; loads biased to small counts so
  counters reach zero), then a sweep of every instruction x CC x CCEN x RLD x
  CI, counter zero and non-zero, from stacks holding 0, 1, half, depth-1 and
  depth words.
- The random stream covers, at depth 9: ~4,400 pushes onto a full stack,
  ~6,900 pops or F reads from an empty stack, and over 1,100 executions of
  each of RFCT, RPCT and TWB with the counter at zero.
- Planting an off-by-one in FULL, a stack pointer that advances past full,
  or a TWB that does not decrement makes the sweep fail.
- Not covered: timing.
