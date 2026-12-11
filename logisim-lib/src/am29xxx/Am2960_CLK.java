package am29xxx;

/** Am2960 with its latches clocked (Am2960_CLK/rtl). */
public class Am2960_CLK extends Am2960 {
  public Am2960_CLK() {
    super("Am2960_CLK", "CLK " + PINS);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] q = latches(in, 1, s.r);
    if (rise(in, prev, 0)) System.arraycopy(q, 0, s.r, 0, 4);
    outputs(in, 1, q, out);
  }
}
