package am29xxx;

/** Am2918 quad D register with standard and three-state outputs (rtl/am2918*.v). */
public class Am2918 extends Chip {
  public Am2918() {
    super("Am2918", "CP D:4 OE_n | Q:4 Y:4 Y_oe");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(1);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    if (rise(in, prev, 0)) s.r[0] = in[1];
    out[0] = s.r[0];
    out[1] = s.r[0];
    out[2] = in[2] == 0 ? 1 : 0;
  }
}
