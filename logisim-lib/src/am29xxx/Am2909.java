package am29xxx;

/** Am2909 four-bit microprogram sequencer (rtl/am2909*.v); also the Am2911 core. */
public class Am2909 extends Chip {
  public Am2909() {
    super("Am2909", "CP S:2 FE_n PUP RE_n R:4 D:4 ORI:4 ZERO_n OE_n CN | Y:4 Y_oe CN4");
  }

  protected Am2909(String name, String pins) {
    super(name, pins);
  }

  @Override
  protected ChipState newState() {
    return new ChipState(3, 4);          // uPC, AR, SP; file
  }

  /** One cycle of the core: cp, s, fe_n, pup, re_n, r, d, ori, zero_n, oe_n, cn. */
  static void core(boolean edge, long s, long fe, long pup, long re, long r, long d, long ori,
                   long zero, long oe, long cn, long[] out, ChipState st) {
    long[] f = st.m[0];
    for (int pass = 0; pass < 2; pass++) {
      long upc = st.r[0], ar = st.r[1], sp = st.r[2];
      long x = switch ((int) s) {
        case 0 -> upc;
        case 1 -> ar;
        case 2 -> f[(int) sp];
        default -> d;
      };
      long y = zero != 0 ? (x | ori) & 15 : 0;
      if (pass == 0 && edge) {
        long spUp = (sp + 1) & 3;
        if (fe == 0 && pup != 0) f[(int) spUp] = upc;
        if (fe == 0) st.r[2] = pup != 0 ? spUp : (sp - 1) & 3;
        if (re == 0) st.r[1] = r;
        st.r[0] = (y + cn) & 15;
        continue;
      }
      out[0] = y;
      out[1] = oe ^ 1;
      out[2] = cn != 0 && y == 15 ? 1 : 0;
      return;
    }
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    core(rise(in, prev, 0), in[1], in[2], in[3], in[4], in[5], in[6], in[7], in[8], in[9],
         in[10], out, s);
  }
}
