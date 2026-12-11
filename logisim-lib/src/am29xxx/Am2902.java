package am29xxx;

/** Am2902 high-speed look-ahead carry generator (rtl/am2902.v). */
public class Am2902 extends Chip {
  public Am2902() {
    super("Am2902", "CN Gi_n:4 Pi_n:4 | CNX CNY CNZ G_n P_n");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(0);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long cn = in[0], g = ~in[1] & 15, p = ~in[2] & 15;
    long g0 = g & 1, g1 = g >> 1 & 1, g2 = g >> 2 & 1, g3 = g >> 3 & 1;
    long p0 = p & 1, p1 = p >> 1 & 1, p2 = p >> 2 & 1, p3 = p >> 3 & 1;
    out[0] = g0 | p0 & cn;
    out[1] = g1 | p1 & g0 | p1 & p0 & cn;
    out[2] = g2 | p2 & g1 | p2 & p1 & g0 | p2 & p1 & p0 & cn;
    out[3] = (g3 | p3 & g2 | p3 & p2 & g1 | p3 & p2 & p1 & g0) ^ 1;
    out[4] = p == 15 ? 0 : 1;
  }
}
