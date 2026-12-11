package am29xxx;

/** Am2910 microprogram controller, nine-word stack (rtl/am2910*.v). */
public class Am2910 extends Chip {
  public Am2910() {
    super("Am2910", "CP I:4 CC_n CCEN_n RLD_n CI OE_n D:12 | Y:12 Y_OE FULL_n PL_n MAP_n VECT_n");
  }

  static final int DEPTH = 9;

  @Override
  protected ChipState newState() {
    return new ChipState(3, DEPTH);      // uPC, R, SP; stack
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] mem = s.m[0];
    int i = (int) in[1];
    boolean pass = in[3] != 0 || in[2] == 0;
    long d = in[7];
    for (int k = 0; k < 2; k++) {
      long upc = s.r[0], r = s.r[1];
      int sp = (int) s.r[2];
      boolean rz = r == 0, full = sp == DEPTH;
      int ysel = 0, stk = 0, rc = 0, en = 0;       // y: 0 uPC 1 R 2 F 3 D 4 zero
      switch (i) {
        case 0 -> { ysel = 4; stk = 3; }
        case 1 -> { if (pass) { ysel = 3; stk = 1; } }
        case 2 -> { ysel = 3; en = 1; }
        case 3 -> { if (pass) ysel = 3; }
        case 4 -> { stk = 1; if (pass) rc = 2; }
        case 5 -> { ysel = pass ? 3 : 1; stk = 1; }
        case 6 -> { if (pass) ysel = 3; en = 2; }
        case 7 -> ysel = pass ? 3 : 1;
        case 8 -> { if (rz) stk = 2; else { ysel = 2; rc = 1; } }
        case 9 -> { if (!rz) { ysel = 3; rc = 1; } }
        case 10 -> { if (pass) { ysel = 2; stk = 2; } }
        case 11 -> { if (pass) { ysel = 3; stk = 2; } }
        case 12 -> rc = 2;
        case 13 -> { if (pass) stk = 2; else ysel = 2; }
        case 14 -> { }
        default -> {
          if (pass) stk = 2;
          else if (rz) { ysel = 3; stk = 2; }
          else ysel = 2;
          if (!rz) rc = 1;
        }
      }
      if (in[4] == 0) rc = 2;
      long f = sp == 0 ? mem[0] : mem[sp - 1];
      long y = switch (ysel) {
        case 1 -> r;
        case 2 -> f;
        case 3 -> d;
        case 4 -> 0;
        default -> upc;
      };
      if (k == 0 && rise(in, prev, 0)) {
        if (rc == 2) s.r[1] = d;
        else if (rc == 1) s.r[1] = (r - 1) & 0xFFF;
        if (stk == 1) {
          mem[full ? DEPTH - 1 : sp] = upc;
          if (!full) s.r[2] = sp + 1;
        } else if (stk == 2) {
          if (sp != 0) s.r[2] = sp - 1;
        } else if (stk == 3) s.r[2] = 0;
        s.r[0] = (y + in[5]) & 0xFFF;
        continue;
      }
      out[0] = y;
      out[1] = in[6] ^ 1;
      out[2] = full ? 0 : 1;
      out[3] = en == 0 ? 0 : 1;
      out[4] = en == 1 ? 0 : 1;
      out[5] = en == 2 ? 0 : 1;
      return;
    }
  }
}
