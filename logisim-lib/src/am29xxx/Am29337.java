package am29xxx;

/** Am29337 sixteen-bit bounds checker (rtl/am29337*.v). */
public class Am29337 extends Chip {
  public Am29337() {
    super("Am29337", "CP D:16 ENL ENU CIL CIU SIGNED | COL COU OOB");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(2);             // lower, upper
  }

  static long co(long a, long b, long ci, long signed) {
    long ua = a ^ (signed << 15), ub = b ^ (signed << 15);
    return ua < ub || ua == ub && ci != 0 ? 1 : 0;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long d = in[1];
    if (rise(in, prev, 0)) {
      if (in[2] != 0) s.r[0] = d;
      if (in[3] != 0) s.r[1] = d;
    }
    out[0] = co(s.r[0], d, in[4], in[6]);
    out[1] = co(d, s.r[1], in[5], in[6]);
    out[2] = out[0] & out[1] ^ 1;
  }
}
