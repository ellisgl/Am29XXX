package am29xxx;

/** Am29101 sixteen-bit microprocessor slice (rtl/am29101*.v). */
public class Am29101 extends Chip {
  public Am29101() {
    super("Am29101", "CP I:9 A:4 B:4 D:16 CN OE_n RAM0_in RAM15_in Q0_in Q15_in"
        + " | Y:16 Y_OE F15 F_ZERO CN16 OVR P_n G_n RAM0_out RAM0_oe RAM15_out RAM15_oe"
        + " Q0_out Q0_oe Q15_out Q15_oe");
  }

  static final long M = 0xFFFF;

  @Override
  protected ChipState newState() {
    return new ChipState(1, 16);
  }

  /** {F, CN16, OVR, P_n, G_n}. */
  static long[] alu(int fn, long r, long s, long cn) {
    long rc = fn == 1 ? ~r & M : r, sc = fn == 2 ? ~s & M : s;
    long sum = rc + sc + cn, gsum = rc + sc;
    long c15 = (sum >> 15 ^ rc >> 15 ^ sc >> 15) & 1;
    return switch (fn) {
      case 0, 1, 2 -> new long[] {sum & M, sum >> 16, (sum >> 16) ^ c15, (rc | sc) == M ? 0 : 1,
                                  (gsum >> 16) ^ 1};
      case 3 -> new long[] {r | s, 0, 0, 1, 1};
      case 4 -> new long[] {r & s, 0, 0, 1, 1};
      case 5 -> new long[] {~r & s & M, 0, 0, 1, 1};
      case 6 -> new long[] {r ^ s, 0, 0, 1, 1};
      default -> new long[] {~(r ^ s) & M, 0, 0, 1, 1};
    };
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState st) {
    long[] ram = st.m[0];
    int i = (int) in[1], src = i & 7, fn = i >> 3 & 7, dest = i >> 6 & 7;
    boolean ramWe = (dest & 6) != 0, dn = dest == 4 || dest == 5, up = dest >= 6;
    boolean qShift = dest == 4 || dest == 6;
    long d = in[4];
    for (int k = 0; k < 2; k++) {
      long a = ram[(int) in[2]], b = ram[(int) in[3]], q = st.r[0];
      long r = (src & 4) != 0 && (src & 3) != 0 ? d : (src & 6) != 0 ? 0 : a;
      long s = switch (src) {
        case 1, 3 -> b;
        case 4, 5 -> a;
        case 7 -> 0;
        default -> q;
      };
      long[] al = alu(fn, r, s, in[5]);
      long f = al[0];
      if (k == 0 && rise(in, prev, 0)) {
        long ramd = dn ? in[8] << 15 | f >> 1 : up ? (f << 1 | in[7]) & M : f;
        long qn = dest == 0 ? f : qShift && dn ? in[10] << 15 | q >> 1
            : qShift && up ? (q << 1 | in[9]) & M : q;
        if (ramWe) ram[(int) in[3]] = ramd;
        st.r[0] = qn;
        continue;
      }
      long[] o = {dest == 2 ? a : f, in[6] ^ 1, f >> 15, f == 0 ? 1 : 0, al[1], al[2], al[3],
                  al[4], f & 1, dn ? 1 : 0, f >> 15, up ? 1 : 0, q & 1, dn ? 1 : 0, q >> 15,
                  up ? 1 : 0};
      System.arraycopy(o, 0, out, 0, o.length);
    }
  }
}
