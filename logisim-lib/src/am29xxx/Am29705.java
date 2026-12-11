package am29xxx;

/**
 * Am29705 16-word by 4-bit two-port RAM (rtl/am29705*.v): a level-written RAM and two
 * transparent output latches, updated on every evaluation.
 */
public class Am29705 extends Chip {
  public Am29705() {
    super("Am29705", "A:4 B:4 D:4 WE1_n WE2_n LE ALO_n OEA_n OEB_n | YA:4 YA_oe YB:4 YB_oe");
  }

  static final int YA = 16, YB = 17;

  @Override
  protected ChipState newState() {
    return new ChipState(18);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] r = s.r;
    int a = (int) in[0], b = (int) in[1];
    if (in[3] == 0 && in[4] == 0) r[b] = in[2];
    if (in[6] == 0) r[YA] = 0;
    else if (in[5] != 0) r[YA] = r[a];
    if (in[5] != 0) r[YB] = r[b];
    out[0] = r[YA];
    out[1] = 1 - in[7];
    out[2] = r[YB];
    out[3] = 1 - in[8];
  }
}
