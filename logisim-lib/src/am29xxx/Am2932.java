package am29xxx;

/** Am2932 program control unit: the Am2930 with a fixed instruction map (rtl/am2932.v). */
public class Am2932 extends Am2930 {
  public Am2932() {
    super("Am2932", "CP I:4 D:4 CN CI | Y:4 Y_oe CN4 CI4 FULL_n");
  }

  static final int[] OP = {0, 31, 12, 13, 1, 17, 11, 28, 2, 6, 8, 16, 21, 22, 27, 10};

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] o = core(rise(in, prev, 0), OP[(int) in[1]], 0, 0, 1, 0, in[2], in[3], in[4], s);
    out[0] = o[0];
    out[1] = o[1];
    out[2] = o[2];
    out[3] = o[5];
    out[4] = o[7];
  }
}
