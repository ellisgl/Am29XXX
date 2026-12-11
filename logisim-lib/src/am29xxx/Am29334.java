package am29xxx;

/** Am29334 64 x 18 four-port dual-access register file, latch RAM (rtl/am29334*.v). */
public class Am29334 extends Chip {
  static final String PINS = "ARA:6 AWA:6 ARB:6 AWB:6 DA:18 DB:18 WEAC_n WEAL_n WEAH_n WEBC_n"
      + " WEBL_n WEBH_n LEA LEB OEA_n OEB_n | YA:18 YA_oe YB:18 YB_oe";

  public Am29334() {
    super("Am29334", PINS);
  }

  protected Am29334(String name, String pins) {
    super(name, pins);
  }

  @Override
  protected ChipState newState() {
    return new ChipState(2, 64, 64);     // YA, YB; low and high bytes
  }

  static final long LO = 0x1FF;

  /** Byte enables {lo, hi} of port p (0 A, 1 B) and its address; o = offset of ARA. */
  static int addr(long[] in, int o, int p) {
    return (int) (in[o + 6 + 3 * p] == 0 ? in[o + 1 + 2 * p] : in[o + 2 * p]);
  }

  static boolean be(long[] in, int o, int p, int hi) {
    return in[o + 6 + 3 * p] == 0 && in[o + 7 + 3 * p + hi] == 0;
  }

  /** Data read at port p's address after this cycle's writes (port B wins). */
  static long read(long[] in, int o, ChipState s, int p, boolean bypass) {
    int a = addr(in, o, p), aa = addr(in, o, 0), ab = addr(in, o, 1);
    long v = 0;
    for (int h = 0; h < 2; h++) {
      long[] m = s.m[h];
      long byt = m[a];
      if (bypass) {
        if (be(in, o, 1, h) && ab == a) byt = in[o + 5] >> 9 * h & LO;
        else if (be(in, o, 0, h) && aa == a) byt = in[o + 4] >> 9 * h & LO;
      }
      v |= byt << 9 * h;
    }
    return v;
  }

  /** Write both ports (port B wins on a clash). */
  static void write(long[] in, int o, ChipState s) {
    for (int p = 0; p < 2; p++)
      for (int h = 0; h < 2; h++)
        if (be(in, o, p, h)) s.m[h][addr(in, o, p)] = in[o + 4 + p] >> 9 * h & LO;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    write(in, 0, s);
    if (in[12] != 0) s.r[0] = read(in, 0, s, 0, false);
    if (in[13] != 0) s.r[1] = read(in, 0, s, 1, false);
    out[0] = s.r[0];
    out[1] = in[14] ^ 1;
    out[2] = s.r[1];
    out[3] = in[15] ^ 1;
  }
}
