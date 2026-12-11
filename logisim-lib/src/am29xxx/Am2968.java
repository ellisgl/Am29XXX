package am29xxx;

/**
 * Am2968 dynamic memory controller (rtl/am2968*.v). The input latches follow LE on every
 * evaluation and the refresh counters step on RASI's falling edge; Am2968_CLK adds a CLK pin
 * and does both on its rising edge.
 */
public class Am2968 extends Chip {
  static final int ROWL = 0, COLL = 1, BANKL = 2, ROWC = 3, COLC = 4, BANKC = 5, RASIQ = 6;
  static final String PINS = "A:18 SEL:2 LE MSEL CS_n OE_n MC:2 RASI CASI"
      + " | Q:9 RAS_n:4 CAS_n:4 OUT_oe";

  public Am2968() {
    super("Am2968", PINS);
  }

  protected Am2968(String name, String pins) {
    super(name, pins);
  }

  @Override
  protected ChipState newState() {
    return new ChipState(7);
  }

  /** Index of pin A (1 when there is a CLK pin first). */
  protected int base() {
    return 0;
  }

  static long dec(long b) {
    return ~(1L << b) & 0xF;
  }

  void latch(long[] in, long[] g, int o) {
    if (in[o + 2] != 0) {
      g[ROWL] = in[o] & 0x1FF;
      g[COLL] = in[o] >> 9 & 0x1FF;
      g[BANKL] = in[o + 1];
    }
  }

  static void count(long[] g, long mc) {
    if (mc == 0) {
      g[ROWC] = g[ROWC] + 1 & 0x1FF;
    } else if (mc == 1) {
      boolean re = g[ROWC] == 0x1FF, ce = g[COLC] == 0x1FF;
      g[ROWC] = g[ROWC] + 1 & 0x1FF;
      if (re) {
        g[COLC] = g[COLC] + 1 & 0x1FF;
        if (ce) g[BANKC] = g[BANKC] + 1 & 3;
      }
    } else if (mc == 3) {
      g[ROWC] = 0;
      g[COLC] = 0;
      g[BANKC] = 0;
    }
  }

  protected void update(long[] in, long[] prev, long[] g, int o) {
    latch(in, g, o);
    if (fall(in, prev, o + 7)) count(g, in[o + 6]);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] g = s.r;
    int o = base();
    update(in, prev, g, o);
    long msel = in[o + 3], cs = in[o + 4], mc = in[o + 6], rasi = in[o + 7], casi = in[o + 8];
    long q;
    if (mc == 0) q = g[ROWC];
    else if (mc == 1) q = msel != 0 ? g[COLC] : g[ROWC];
    else if (mc == 2) q = cs != 0 ? 0 : msel != 0 ? g[COLL] : g[ROWL];
    else q = 0;
    long ras = rasi == 0 ? 0xF : mc != 2 ? 0 : cs != 0 ? 0xF : dec(g[BANKL]);
    long cas = casi == 0 ? 0xF : mc == 1 ? dec(g[BANKC])
        : mc == 2 && cs == 0 ? dec(g[BANKL]) : 0xF;
    out[0] = q;
    out[1] = ras;
    out[2] = cas;
    out[3] = in[o + 5] == 0 ? 1 : 0;
  }
}
