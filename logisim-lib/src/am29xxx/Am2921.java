package am29xxx;

/** Am2921 one-of-eight decoder with three-state outputs and polarity control (rtl/am2921*.v). */
public class Am2921 extends Chip {
  public Am2921() {
    super("Am2921", "A B C E1_n E2_n E3 E4 POL OE1_n OE2_n | Y:8 Y_oe");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(0);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    boolean en = in[3] == 0 && in[4] == 0 && in[5] == 1 && in[6] == 1;
    long dec = en ? 1L << (in[0] | in[1] << 1 | in[2] << 2) : 0;
    out[0] = (in[7] != 0 ? ~dec : dec) & 0xFF;
    out[1] = in[8] == 0 && in[9] == 0 ? 1 : 0;
  }
}
