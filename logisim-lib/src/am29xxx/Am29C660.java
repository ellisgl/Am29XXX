package am29xxx;

/** Am29C660 32-bit CMOS cascadable error detection and correction unit, latches. */
public class Am29C660 extends Chip {
  static final String PINS = "DATA_in:32 CB:8 LE_IN LE_OUT_GENERATE LE_DIAG CODE_ID:2"
      + " DIAG_MODE:2 CORRECT OE_BYTE_n:4 OE_SC_n | DATA_out:32 DATA_oe:4 SC:8 SC_oe ERROR_n MULT_n";

  public Am29C660() {
    super("Am29C660", PINS);
  }

  protected Am29C660(String name, String pins) {
    super(name, pins);
  }

  @Override
  protected ChipState newState() {
    return new ChipState(4);             // DIL, CL, DL, DOL
  }

  // check-bit rows CX, C0, C1, C2, C4, C8, C16, C32 for the 32-bit code and the 64-bit low/high
  static final long[][] ROWS = {
      {0xb42e4bd1L, 0x15571557L, 0xa699a699L, 0x38e338e3L, 0xc0fcc0fcL, 0xff00ff00L, 0xff0000ffL, 0},
      {0x4b2e4b2eL, 0x15571557L, 0xa699a699L, 0x38e338e3L, 0xc0fcc0fcL, 0xff00ff00L, 0xff0000ffL,
       0xff0000ffL},
      {0xb4d1b4d1L, 0x15571557L, 0xa699a699L, 0x38e338e3L, 0xc0fcc0fcL, 0xff00ff00L, 0xff0000ffL,
       0x00ffff00L}};
  static final int[][] COLS = new int[3][32];  // each data bit's check-bit column

  static {
    for (int t = 0; t < 3; t++)
      for (int i = 0; i < 32; i++)
        for (int k = 0; k < 8; k++) COLS[t][i] |= (int) (ROWS[t][k] >> i & 1) << k;
  }

  static int gen(long d, int t) {
    int g = 0;
    for (int k = 0; k < 8; k++) g |= (Long.bitCount(d & ROWS[t][k]) & 1) << k;
    return g;
  }

  /** {id, gen, dgen, det, use_dl, pass, init, corr}; o = DATA_in. */
  static int[] control(long[] in, int o, long dl) {
    boolean internal = in[o + 5] == 1;
    int cid = (int) (internal ? dl >> 8 & 3 : in[o + 5]);
    int dm = (int) (internal ? dl >> 10 & 3 : in[o + 6]);
    int cEn = (int) (internal ? dl >> 12 & 1 : in[o + 7]);
    boolean genN = in[o + 3] != 0;
    boolean pass = dm == 3 && cEn == 0, init = dm == 3 && cEn != 0;
    boolean dgen = dm == 1 && !genN, gen = dm != 3 && dm != 1 && !genN || init;
    boolean det = dm != 3 && genN;
    boolean useDl = dgen || det && dm == 2;
    return new int[] {cid == 1 ? 0 : cid, gen ? 1 : 0, dgen ? 1 : 0, det ? 1 : 0, useDl ? 1 : 0,
                      pass ? 1 : 0, init ? 1 : 0, det && cEn != 0 ? 1 : 0};
  }

  /** {SC, ERROR_n, MULT_n, DOL_IN}. */
  static long[] core(long[] in, int o, long dil, long cl, long dl) {
    int[] c = control(in, o, dl);
    int id = c[0];
    boolean gen = c[1] != 0, dgen = c[2] != 0, det = c[3] != 0, useDl = c[4] != 0;
    boolean pass = c[5] != 0, corr = c[7] != 0;
    int g = id == 2 ? gen(dil, 1) : id == 3 ? gen(dil, 2) ^ 0x0C : (gen(dil, 0) ^ 0x0C) & 0x7F;
    int dl8 = (int) (dl & 0xFF), m = useDl && id != 3 ? dl8 : (int) cl;
    int s = gen && id != 3 ? g : g ^ m;
    int v = pass || dgen && id == 3 ? (int) cl : dgen ? dl8 : s;
    int sc = v | (id == 0 ? 0x80 : 0);
    int sm = id == 0 ? s & 0x7F : s;
    boolean dataBit = false;
    for (int i = 0; i < 32; i++)
      if (id == 0 ? sm == COLS[0][i] : sm == COLS[1][i] || sm == COLS[2][i]) dataBit = true;
    boolean checkBit = sm != 0 && (sm & (sm - 1)) == 0;
    int errorN = det && sm != 0 ? 0 : 1;
    int multN = det && sm != 0 && !dataBit && !checkBit ? 0 : 1;
    int x = id == 2 ? (int) in[o + 1] : s;
    long flip = 0;
    for (int i = 0; i < 32; i++) {
      boolean f = id == 2 ? x == COLS[1][i] : id == 3 ? x == COLS[2][i] : (x & 0x7F) == COLS[0][i];
      if (f) flip |= 1L << i;
    }
    return new long[] {sc, errorN, multN, corr ? dil ^ flip : dil};
  }

  static long[] latches(long[] in, int o, long[] l) {
    long dl = in[o + 4] != 0 ? in[o] : l[2];
    boolean init = control(in, o, dl)[6] != 0;
    long dil = init ? 0 : in[o + 2] != 0 ? in[o] : l[0];
    long cl = in[o + 2] != 0 ? in[o + 1] : l[1];
    long dol = in[o + 3] != 0 ? core(in, o, dil, cl, dl)[3] : l[3];
    return new long[] {dil, cl, dl, dol};
  }

  static void outputs(long[] in, int o, long[] q, long[] out) {
    long[] c = core(in, o, q[0], q[1], q[2]);
    out[0] = q[3];
    out[1] = ~in[o + 8] & 15;
    out[2] = c[0];
    out[3] = in[o + 9] ^ 1;
    out[4] = c[1];
    out[5] = c[2];
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] q = latches(in, 0, s.r);
    System.arraycopy(q, 0, s.r, 0, 4);
    outputs(in, 0, q, out);
  }
}
