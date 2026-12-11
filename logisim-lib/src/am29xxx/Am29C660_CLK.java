package am29xxx;

/** Am29C660 with its latches clocked (Am29C660_CLK/rtl). */
public class Am29C660_CLK extends Am29C660 {
  public Am29C660_CLK() {
    super("Am29C660_CLK", "CLK " + PINS);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] q = latches(in, 1, s.r);
    if (rise(in, prev, 0)) System.arraycopy(q, 0, s.r, 0, 4);
    outputs(in, 1, q, out);
  }
}
