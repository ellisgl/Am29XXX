package am29xxx;

/** Am29818 SSR diagnostics / WCS pipeline register (rtl/am29818*.v). */
public class Am29818 extends Chip {
  public Am29818() {
    super("Am29818", "DCLK PCLK MODE SDI OEY_n D_in:8 Y_in:8 | SDO D_out:8 D_oe Y_out:8 Y_oe");
  }

  static final int S = 0, P = 1, DOE = 2;

  @Override
  protected ChipState newState() {
    return new ChipState(3);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState st) {
    long[] r = st.r;
    long mode = in[2], sdi = in[3];
    boolean dck = rise(in, prev, 0), pck = rise(in, prev, 1);
    if (dck || pck) {
      long d = r[DOE] != 0 ? r[S] : in[5];
      long y = in[4] != 0 ? in[6] : r[P];
      long ns = r[S], np = r[P], ndoe = r[DOE];
      if (dck) {
        if (mode == 0) ns = (r[S] << 1 | sdi) & 0xFF;
        else if (sdi == 0) ns = y;
        ndoe = mode & sdi;
      }
      if (pck) np = mode != 0 ? r[S] : d;
      r[S] = ns;
      r[P] = np;
      r[DOE] = ndoe;
    }
    out[0] = mode != 0 ? sdi : r[S] >> 7;
    out[1] = r[S];
    out[2] = r[DOE];
    out[3] = r[P];
    out[4] = 1 - in[4];
  }
}
