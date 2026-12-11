package am29xxx;

/** Am2968_CLK: the Am2968 on one clock (rtl/am2968_clk*.v). */
public class Am2968_CLK extends Am2968 {
  public Am2968_CLK() {
    super("Am2968_CLK", "CLK " + PINS);
  }

  @Override
  protected int base() {
    return 1;
  }

  /** Outputs use the state before the edge, so the edge is applied after them. */
  @Override
  protected void update(long[] in, long[] prev, long[] g, int o) {
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] g = s.r;
    if (rise(in, prev, 0)) {
      if (g[RASIQ] != 0 && in[8] == 0) count(g, in[7]);
      g[RASIQ] = in[8];
      latch(in, g, 1);
    }
    super.eval(in, prev, out, s);
  }
}
