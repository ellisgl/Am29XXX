package am29xxx;

/** Am2958 octal inverting buffer with three-state outputs, two groups of four (rtl/am2958*.v). */
public class Am2958 extends Chip {
  public Am2958() {
    super("Am2958", "G1_n G2_n A1:4 A2:4 | Y1:4 Y1_oe Y2:4 Y2_oe");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(0);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    out[0] = ~in[2] & 0xF;
    out[1] = in[0] == 0 ? 1 : 0;
    out[2] = ~in[3] & 0xF;
    out[3] = in[1] == 0 ? 1 : 0;
  }
}
