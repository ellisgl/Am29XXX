package am29xxx;

/** Am2930 four-bit program control unit (rtl/am2930*.v); also the Am2932 core. */
public class Am2930 extends Chip {
  public Am2930() {
    super("Am2930", "CP I:5 CC_n IEN_n RE_n OE_n D:4 CN CI"
        + " | Y:4 Y_oe CN4 G_n P_n CI4 EMPTY_n FULL_n");
  }

  protected Am2930(String name, String pins) {
    super(name, pins);
  }

  @Override
  protected ChipState newState() {
    return new ChipState(3, 18);         // PC, R, SP; stack (1..17)
  }

  /** Outputs: Y, Y_oe, CN4, G_n, P_n, CI4, EMPTY_n, FULL_n. */
  static long[] core(boolean edge, int i, long ccN, long ienN, long reN, long oeN, long d, long cn,
                     long ci, ChipState st) {
    long[] ram = st.m[0];
    int op = (i & 16) != 0 && ccN != 0 ? 1 : i;
    int aSrc = 1;
    boolean bD = false, bR = false, add = false, toPc = false, incOk = true, pushPc = false;
    boolean pushD = false, pop = false, rstSp = false, yOff = false;
    switch (op) {
      case 0 -> { aSrc = 0; toPc = true; rstSp = true; }
      case 1, 8, 10 -> { }
      case 2 -> aSrc = 2;
      case 3 -> { aSrc = 0; bD = true; }
      case 4, 9 -> { aSrc = 2; bD = true; add = true; }
      case 5 -> { bD = true; add = true; }
      case 6 -> { bR = true; add = true; }
      case 7 -> { aSrc = 3; bD = true; add = true; }
      case 11 -> pushPc = true;
      case 12 -> pushD = true;
      case 13 -> { aSrc = 3; pop = true; }
      case 14 -> pop = true;
      case 15, 30 -> incOk = false;
      case 16, 22 -> { aSrc = 2; toPc = true; }
      case 17, 23 -> { aSrc = 0; bD = true; toPc = true; }
      case 18, 24 -> { aSrc = 0; toPc = true; }
      case 19, 25 -> { aSrc = 2; bD = true; add = true; toPc = true; }
      case 20, 26 -> { bD = true; add = true; toPc = true; }
      case 21, 27 -> { bR = true; add = true; toPc = true; }
      case 28 -> { aSrc = 3; toPc = true; pop = true; }
      case 29 -> { aSrc = 3; bD = true; add = true; toPc = true; pop = true; }
      default -> { incOk = false; yOff = true; }
    }
    if (op >= 22 && op <= 27) pushPc = true;
    boolean stkEn = ienN == 0;
    int rSel = stkEn && op == 8 ? 1 : stkEn && op == 9 ? 2 : 0;
    boolean rLoad = stkEn && (op == 8 || op == 9 || op == 10) || reN == 0;
    boolean push = pushPc || pushD;
    long[] out = new long[8];
    for (int k = 0; k < 2; k++) {
      long pc = st.r[0], r = st.r[1];
      int sp = (int) st.r[2];
      long s = sp == 0 ? 0 : ram[sp];
      long a = switch (aSrc) {
        case 0 -> 0;
        case 1 -> pc;
        case 2 -> r;
        default -> s;
      };
      long b = bD ? d : bR ? r : 0;
      long cin = add ? cn : 0;
      long s5 = a + b + cin, sum = s5 & 15;
      long gi = a & b, pi = a | b;
      long grpG = (gi >> 3 & 1) | (pi >> 3 & 1) & (gi >> 2 & 1) | (pi >> 3 & pi >> 2 & 1) & (gi >> 1 & 1)
          | (pi >> 3 & pi >> 2 & pi >> 1 & 1) & (gi & 1);
      boolean full = sp == 17, empty = sp == 0;
      long x = toPc ? sum : pc;
      long i5 = x + (incOk ? ci : 0);
      if (k == 0 && edge) {
        long rin = rSel == 1 ? pc : rSel == 2 ? sum : d;
        if (rLoad) st.r[1] = rin;
        if (stkEn && !rstSp && push && !full) ram[sp + 1] = pushD ? d : pc;
        if (stkEn) {
          if (rstSp) st.r[2] = 0;
          else if (push && !full) st.r[2] = sp + 1;
          else if (pop && !empty) st.r[2] = sp - 1;
          st.r[0] = i5 & 15;
        }
        continue;
      }
      out[0] = sum;
      out[1] = oeN == 0 && !yOff ? 1 : 0;
      out[2] = s5 >> 4;
      out[3] = grpG ^ 1;
      out[4] = pi == 15 ? 0 : 1;
      out[5] = i5 >> 4;
      out[6] = empty ? 0 : 1;
      out[7] = full || sp == 16 && push ? 0 : 1;
    }
    return out;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] o = core(rise(in, prev, 0), (int) in[1], in[2], in[3], in[4], in[5], in[6], in[7],
                    in[8], s);
    System.arraycopy(o, 0, out, 0, 8);
  }
}
