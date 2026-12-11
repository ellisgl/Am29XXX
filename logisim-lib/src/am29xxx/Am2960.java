package am29xxx;

/** Am2960 sixteen-bit error detection and correction unit, latches (rtl/am2960*.v). */
public class Am2960 extends Chip {
  static final String PINS = "DATA_in:16 CB:7 LE_IN LE_OUT LE_DIAG GENERATE_n CORRECT PASS_THRU"
      + " DIAG_MODE:2 CODE_ID:3 OE_BYTE0_n OE_BYTE1_n OE_SC_n"
      + " | DATA_out:16 DATA_oe0 DATA_oe1 SC:7 SC_oe ERROR_n MULT_n";

  public Am2960() {
    super("Am2960", PINS);
  }

  protected Am2960(String name, String pins) {
    super(name, pins);
  }

  @Override
  protected ChipState newState() {
    return new ChipState(4);             // DIL, CL, DL, DOL latches
  }

  static int b(long v, int i) {
    return (int) (v >> i & 1);
  }

  static int x(long v) {
    return Long.bitCount(v) & 1;
  }

  static int pk(int... bits) {           // bits[0] is the msb
    int v = 0;
    for (int t : bits) v = v << 1 | t;
    return v;
  }

  static final int[] LO_BIT = new int[16], HI_BIT = new int[16];
  static final int[] TOME = {0b0000_1110_1110_1000, 0b1111_0000_0000_1110,
      0b0000_0000_0000_1110, 0b1111_0000_0000_1111, 0b1111_0000_0000_1110,
      0b1111_0000_0000_0000, 0b1111_0000_0000_1111, 0b1111_1111_1111_0000};

  static {
    int[][] lo = {{3, 5}, {5, 1}, {6, 2}, {7, 6}, {10, 3}, {11, 7}, {13, 0}, {14, 4}};
    int[][] hi = {{1, 3}, {2, 6}, {4, 0}, {5, 4}, {8, 1}, {9, 5}, {10, 7}, {12, 2}};
    for (int[] e : lo) LO_BIT[e[0]] = 1 << e[1];
    for (int[] e : hi) HI_BIT[e[0]] = 1 << e[1];
  }

  /** Control values {id, dm, corr, pass, init, cl_open} from the pins and DL; o = DATA_in. */
  static int[] control(long[] in, int o, long dl) {
    boolean internal = in[o + 9] == 1;
    int id = (int) (internal ? dl >> 8 & 7 : in[o + 9]);
    int dm = (int) (internal ? dl >> 11 & 3 : in[o + 8]);
    int corr = (int) (internal ? dl >> 13 & 1 : in[o + 6]);
    int pass = (int) (internal ? dl >> 14 & 1 : in[o + 7]);
    return new int[] {id, dm, corr, pass, dm == 3 && pass == 0 ? 1 : 0, id == 3 ? 1 : 0};
  }

  /** {SC, ERROR_n, MULT_n, DOL_IN} from the latched data, check bits and DL. */
  static long[] core(long[] in, int o, long d, long c, long dl) {
    int[] ct = control(in, o, dl);
    int id = ct[0], dm = ct[1], corr = ct[2], pass = ct[3], init = ct[4];
    int gen = (int) in[o + 5] ^ 1;
    int cb = (int) in[o + 1];
    // check bit generator
    int pa = x(d & 0x1557), pb = x(d & 0xFF), pc = x(d & 0xFF00), pd = x(d & 0xA699);
    int pe = x(d & 0x38E3), pf = x(d & 0xC0FC);
    int pg1 = x(d & 0xD1), pg2 = x(d & 0x2E), pg3 = x(d & 0x4B00), pg4 = x(d & 0xB400);
    int g = switch (id) {
      case 0 -> pk(1, pc, pf, pe ^ 1, pd ^ 1, pa, pg2 ^ pg3);
      case 2 -> pk(pb, pc, pf, pe ^ 1, pd ^ 1, pa, pg1 ^ pg3);
      case 3 -> pk(pc, pc, pf, pe, pd, pa, pg2 ^ pg4) ^ cb;
      case 4 -> pk(pb, pc, pf, pe ^ 1, pd ^ 1, pa, pg2 ^ pg3);
      case 5 -> pk(pb, pc, pf, pe, pd, pa, pg2 ^ pg3);
      default -> pk(pb, pc, pf, pe, pd, pa, pg1 ^ pg4);
    };
    // syndrome generator
    int m = switch (id) {
      case 0, 4 -> 0x3F;
      case 2 -> 0x7F;
      case 6, 7 -> 0x40;
      default -> 0;
    };
    int dlc = (int) (id == 7 ? (dl >> 7 & 1) << 6 | dl & 0x3F : dl & 0x7F);
    int cc = (int) c, sc;
    if (id == 3 && (pass != 0 || gen != 0 && dm == 1)) sc = cb;
    else if (pass != 0) sc = (cc & m | ~m) & 0x7F;
    else if (gen != 0 && dm == 1) sc = (dlc & m | ~m) & 0x7F;
    else if (gen != 0 || init != 0) sc = g;
    else if (dm == 2) sc = g ^ dlc & m;
    else sc = g ^ cc & m;
    int s = sc & (id != 0 ? 0x7F : 0x3F);
    // error detection
    boolean forced = gen != 0 || init != 0 || pass != 0;
    int ts = id == 2 || id >= 4 ? cb : s;
    int tome = TOME[pk(b(ts, 1), b(ts, 2), b(ts, 3))] >> pk(b(ts, 4), b(ts, 5), b(ts, 6), b(ts, 0))
        & 1;
    int err = b(s, 6) & (b(id, 1) | b(id, 2)) | ((s & 0x3F) != 0 ? 1 : 0);
    int par = b(s, 6) & b(id, 1) ^ x(s & 0x3F);
    int errorN = forced || err == 0 ? 1 : 0;
    int multN = forced ? 1 : id >= 4 ? tome ^ 1 : (err != 0 && par == 0 || tome != 0) ? 0 : 1;
    // error correction
    int cs = id == 0 || id == 3 ? s : cb;
    int key = pk(b(cs, 2), b(cs, 1), b(cs, 4), b(cs, 3));
    int c0 = b(cs, 0), c5 = b(cs, 5), c6 = b(cs, 6);
    boolean loSel, hiSel;
    switch (id) {
      case 0 -> { loSel = c5 == 0; hiSel = c5 != 0; }
      case 2 -> { loSel = c6 == 1 && c5 == 0; hiSel = c6 == 0 && c5 == 1; }
      case 3 -> { loSel = c6 == 0 && c5 == 0; hiSel = c6 == 1 && c5 == 1; }
      case 4 -> { loSel = c0 == 1 && c6 == 1 && c5 == 0; hiSel = c0 == 0 && c6 == 0 && c5 == 1; }
      case 5 -> { loSel = c0 == 0 && c6 == 0 && c5 == 0; hiSel = c0 == 1 && c6 == 1 && c5 == 1; }
      case 6 -> { loSel = c0 == 0 && c6 == 1 && c5 == 0; hiSel = c0 == 1 && c6 == 0 && c5 == 1; }
      default -> { loSel = c0 == 1 && c6 == 0 && c5 == 0; hiSel = c0 == 0 && c6 == 1 && c5 == 1; }
    }
    long fix = (hiSel ? HI_BIT[key] << 8 : 0) | (loSel ? LO_BIT[key] : 0);
    boolean doFix = corr != 0 && gen == 0 && pass == 0 && init == 0;
    long dolIn = init != 0 ? 0 : doFix ? d ^ fix : d;
    return new long[] {sc, errorN, multN, dolIn};
  }

  /** The latch outputs {DIL, CL, DL, DOL} from latch state l (transparent when enabled). */
  static long[] latches(long[] in, int o, long[] l) {
    long dl = in[o + 4] != 0 ? in[o] : l[2];
    int[] ct = control(in, o, dl);
    long dil = ct[4] != 0 ? 0 : in[o + 2] != 0 ? in[o] : l[0];
    long cl = in[o + 2] != 0 || ct[5] != 0 ? in[o + 1] : l[1];
    long dol = in[o + 3] != 0 ? core(in, o, dil, cl, dl)[3] : l[3];
    return new long[] {dil, cl, dl, dol};
  }

  static void outputs(long[] in, int o, long[] q, long[] out) {
    long[] c = core(in, o, q[0], q[1], q[2]);
    out[0] = q[3];
    out[1] = in[o + 10] ^ 1;
    out[2] = in[o + 11] ^ 1;
    out[3] = c[0];
    out[4] = in[o + 12] ^ 1;
    out[5] = c[1];
    out[6] = c[2];
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] q = latches(in, 0, s.r);
    System.arraycopy(q, 0, s.r, 0, 4);
    outputs(in, 0, q, out);
  }
}
