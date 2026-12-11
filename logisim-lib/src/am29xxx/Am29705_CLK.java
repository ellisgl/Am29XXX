package am29xxx;

/** Am29705_CLK: the Am29705 with the RAM and output registers on CLK (rtl/am29705_clk*.v). */
public class Am29705_CLK extends Chip {
  public Am29705_CLK() {
    super("Am29705_CLK",
        "CLK A:4 B:4 D:4 WE1_n WE2_n LE ALO_n OEA_n OEB_n | YA:4 YA_oe YB:4 YB_oe");
  }

  static final int YA = 16, YB = 17;

  @Override
  protected ChipState newState() {
    return new ChipState(18);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] r = s.r;
    if (rise(in, prev, 0)) {
      int a = (int) in[1], b = (int) in[2];
      if (in[4] == 0 && in[5] == 0) r[b] = in[3];
      if (in[7] == 0) r[YA] = 0;
      else if (in[6] != 0) r[YA] = r[a];
      if (in[6] != 0) r[YB] = r[b];
    }
    out[0] = r[YA];
    out[1] = 1 - in[8];
    out[2] = r[YB];
    out[3] = 1 - in[9];
  }
}
