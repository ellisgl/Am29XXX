package am29xxx;

/**
 * Am29114 real-time interrupt controller (rtl/am29114*.v). The interrupt latches are level
 * sensitive (updated on every evaluation); Am29114_CLK samples them on the clock.
 */
public class Am29114 extends Chip {
  public Am29114() {
    this("Am29114");
  }

  protected Am29114(String name) {
    super(name, "CP INT_n:8 IM I:4 IEN_n CS_n MINTA_n CASIN1 CASIN2 RESET PD D_in:8"
        + " | D_out:8 D_oe V:3 V_oe VEN_n MINTR_n CASOUT1 CASOUT2");
  }

  static final int LAT = 0, IR = 1, MK = 2, IS = 3, OUT = 4, VEN = 5, DLY = 6, CI1D = 7;

  @Override
  protected ChipState newState() {
    return new ChipState(8);
  }

  /** Pulse-catching latches; Am29114_CLK keeps them as a register instead. */
  protected boolean levelLatches() {
    return true;
  }

  static int top(long x) {
    return x == 0 ? 0 : 63 - Long.numberOfLeadingZeros(x);
  }

  static long bitop(int op, long cur, long d) {
    return switch (op) {
      case 1 -> cur | d;
      case 2 -> cur & ~d;
      case 3 -> d;
      default -> cur;
    } & 0xFF;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] r = s.r;
    long want = ~in[1] & 0xFF;
    long im = in[2], minta = in[6], ci1in = in[7], ci2 = in[8], reset = in[9], pd = in[10];
    long d = in[11];
    int op = in[4] != 0 ? 3 : (int) in[3];
    if (op >= 4 && in[5] != 0) op = 3;
    for (int pass = 0; pass < 2; pass++) {
      long req = im != 0 ? want : want | (r[LAT] & ~(reset != 0 ? 0xFF : r[IR]));
      if (levelLatches()) r[LAT] = req;
      long act = r[IR] & ~r[MK] & 0xFF;
      boolean det = act != 0;
      int v = top(act);
      boolean anyNow = r[IS] != 0;
      int sNow = top(r[IS]);
      boolean any = pd != 0 ? (r[DLY] >> 3) != 0 : anyNow;
      int sv = pd != 0 ? (int) (r[DLY] & 7) : sNow;
      long ci1 = pd != 0 ? r[CI1D] : ci1in;
      boolean ok = det && (!any || v > sv);
      boolean ack = minta == 0 && r[VEN] == 0;
      if (pass == 0 && rise(in, prev, 0)) {
        long hs = any && ci1 == 0 ? 1L << sv : 0;
        long ir = req | (im != 0 ? 0 : r[IR]);
        if (op == 2) ir &= ~hs;
        if (op >= 12) ir = bitop(op - 11, ir, d);
        if (ack) ir &= ~(1L << r[OUT]);
        long is = r[IS];
        if (op == 1) is &= ~hs;
        if (ack) is |= 1L << r[OUT];
        if (op >= 8 && op <= 10) is = bitop(op - 7, is, d);
        long mk = op >= 4 && op <= 6 ? bitop(op - 3, r[MK], d) : r[MK];
        if (reset != 0 || op == 0) ir = is = mk = 0;
        if (!levelLatches()) r[LAT] = req;
        r[IR] = ir & 0xFF;
        r[IS] = is & 0xFF;
        r[MK] = mk;
        r[OUT] = v;
        r[VEN] = det && ci2 == 0 ? 0 : 1;
        r[DLY] = (anyNow ? 8 : 0) | sNow;
        r[CI1D] = ci1in;
        continue;
      }
      boolean rd = (op == 7 || op == 11 || op == 15) && reset == 0;  // RESET turns D off
      out[0] = op == 7 ? r[MK] : op == 11 ? r[IS] : op == 15 ? r[IR] : 0;
      out[1] = rd ? 1 : 0;
      out[2] = r[OUT];
      out[3] = ack ? 1 : 0;
      out[4] = r[VEN];
      out[5] = ok && minta != 0 && ci1 == 0 && ci2 == 0 ? 0 : 1;
      out[6] = anyNow || ci1in != 0 ? 1 : 0;
      out[7] = det || ci2 != 0 ? 1 : 0;
      return;
    }
  }
}
