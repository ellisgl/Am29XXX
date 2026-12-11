package am29xxx;

/**
 * Am29516 16 x 16-bit multiplier with a clock per register (rtl/am29516*.v). Am29517 extends
 * it with one clock and register enables.
 */
public class Am29516 extends Chip {
  public Am29516() {
    this("Am29516", "CLKX CLKY CLKM CLKL");
  }

  protected Am29516(String name, String clocks) {
    super(name, clocks + " X:16 XM Y_in:16 YM RND FA FT MSPSEL OEP_n OEL_n"
        + " | P:16 P_oe Y_out:16 Y_oe");
  }

  static final int X = 0, XM = 1, Y = 2, YM = 3, RND = 4, MSP = 5, LSP = 6;

  @Override
  protected ChipState newState() {
    return new ChipState(7);
  }

  /** Which registers load now: X, Y, MSP, LSP. */
  protected boolean[] loads(long[] in, long[] prev) {
    return new boolean[] {rise(in, prev, 0), rise(in, prev, 1), rise(in, prev, 2),
        rise(in, prev, 3)};
  }

  static long value(long v, long signed) {
    return signed != 0 && (v & 0x8000) != 0 ? v - 0x10000 : v;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] r = s.r;
    long fa = in[9], ft = in[10], sel = in[11], oep = in[12], oel = in[13];
    for (int pass = 0; pass < 2; pass++) {
      long p = (value(r[X], r[XM]) * value(r[Y], r[YM]) + (r[RND] << (fa != 0 ? 15 : 14)))
          & 0xFFFFFFFFL;
      long msp = fa != 0 ? p >> 16 : (p >> 15) & 0xFFFF;
      long lsp = fa != 0 ? p & 0xFFFF : (p >> 16 & 0x8000) | (p & 0x7FFF);
      long mo = ft != 0 ? msp : r[MSP], lo = ft != 0 ? lsp : r[LSP];
      if (pass == 0) {
        boolean[] ld = loads(in, prev);
        if (ld[0] || ld[1] || ld[2] || ld[3]) {
          long y = oel != 0 ? in[6] : lo;
          if (ld[2]) r[MSP] = msp;
          if (ld[3]) r[LSP] = lsp;
          if (ld[0]) {
            r[X] = in[4];
            r[XM] = in[5];
          }
          if (ld[1]) {
            r[Y] = y;
            r[YM] = in[7];
          }
          if (ld[0] || ld[1]) r[RND] = in[8];
          continue;
        }
      }
      out[0] = sel != 0 ? lo : mo;
      out[1] = 1 - oep;
      out[2] = lo;
      out[3] = 1 - oel;
      return;
    }
  }
}
