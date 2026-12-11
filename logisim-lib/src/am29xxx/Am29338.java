package am29xxx;

/** Am29338 byte queue, asynchronous clocks and latch RAM (rtl/am29338*.v). */
public class Am29338 extends Chip {
  public Am29338() {
    super("Am29338", "QCLK QEN_n DQCLK DQEN_n RESET_n RXMIT_n D:32 PD:4 BQ:2 BSW:2 BDQ:4 POS:2 OE_n"
        + OUTS);
  }

  static final String OUTS =
      " | Y:32 PY:4 Y_oe PDERR PYERR FULL A_FULL EMPTY A_EMPTY CNT:7";

  protected Am29338(String name, String pins) {
    super(name, pins);
  }

  // registers: queue rotation, dequeue rotation, queued bytes, dequeued bytes,
  // slice queue counts (4), slice dequeue counts (4), queue offset, dequeue offset
  static final int QR = 0, DR = 1, QC = 2, DC = 3, QCNT = 4, DCNT = 8, QOFF = 12, DOFF = 13;

  @Override
  protected ChipState newState() {
    return new ChipState(14, 32, 32, 32, 32);
  }

  static int n(long bq) {
    return bq == 0 ? 4 : (int) bq;
  }

  static int m(long bdq) {
    return bdq == 0 ? 16 : (int) bdq;
  }

  static boolean sliceEn(ChipState s, int i, long bq) {
    return ((i - s.r[QR]) & 3) < n(bq);
  }

  static int adj(ChipState s, int i, long bdq) {
    int k = (int) ((i - s.r[DR]) & 3), mm = m(bdq);
    return k < mm ? (mm + 3 - k) >> 2 & 7 : 0;
  }

  static long qptr(ChipState s, int i) {
    return (s.r[QCNT + i] + s.r[QOFF]) & 63;
  }

  static long dptr(ChipState s, int i) {
    return (s.r[DCNT + i] + s.r[DOFF]) & 63;
  }

  static long lane(long v, int i) {
    return v >> 9 * i & 0x1FF;
  }

  /** The 36-bit data rotated into the slices: lane s takes ((s - rot) ^ swap). */
  static long rotate(long v, long rot, long swap) {
    long o = 0;
    for (int i = 0; i < 4; i++) o |= lane(v, (int) (((i - rot) & 3) ^ swap)) << 9 * i;
    return o;
  }

  static long din(long d, long pd) {
    long v = 0;
    for (int i = 0; i < 4; i++) v |= (d >> 8 * i & 0xFF | (pd >> i & 1) << 8) << 9 * i;
    return v;
  }

  static void queue(ChipState s, long bq) {
    for (int i = 0; i < 4; i++) if (sliceEn(s, i, bq)) s.r[QCNT + i] = (s.r[QCNT + i] + 1) & 63;
    s.r[QR] = (s.r[QR] + n(bq)) & 3;
    s.r[QC] = (s.r[QC] + n(bq)) & 127;
  }

  static void dequeue(ChipState s, long bdq) {
    for (int i = 0; i < 4; i++) s.r[DCNT + i] = (s.r[DCNT + i] + adj(s, i, bdq)) & 63;
    s.r[DR] = (s.r[DR] + m(bdq)) & 3;
    s.r[DC] = (s.r[DC] + m(bdq)) & 127;
  }

  static void write(ChipState s, long d, long pd, long bq, long bsw) {
    long ds = rotate(din(d, pd), s.r[QR], bsw);
    for (int i = 0; i < 4; i++)
      if (sliceEn(s, i, bq)) s.m[i][(int) (qptr(s, i) & 31)] = lane(ds, i);
  }

  static int par(long v) {
    return Long.bitCount(v) & 1;
  }

  /** Outputs; o = index of D. */
  static void outputs(long[] in, int o, ChipState s, long[] out) {
    long d = in[o], pd = in[o + 1], bq = in[o + 2], bsw = in[o + 3];
    long qs = 0;
    int full = 0, empty = 0;
    for (int i = 0; i < 4; i++) {
      long qp = qptr(s, i), dp = dptr(s, i);
      qs |= s.m[i][(int) (dp & 31)] << 9 * i;
      if (qp == dp) empty |= 1 << i;
      if (qp == (dp ^ 32)) full |= 1 << i;
    }
    long yo = rotate(qs, -s.r[DR] & 3, 0), y = 0, py = 0;
    for (int i = 0; i < 4; i++) {
      y |= (lane(yo, i) & 0xFF) << 8 * i;
      py |= (lane(yo, i) >> 8) << i;
    }
    int pderr = 0, pyerr = 0;
    for (int i = 0; i < 4; i++) {
      if ((i ^ bsw) < n(bq) && par(d >> 8 * i & 0xFF) != (pd >> i & 1)) pderr = 1;
      if (par(y >> 8 * i & 0xFF) != (py >> i & 1)) pyerr = 1;
    }
    long[] v = {y, py, in[o + 6] ^ 1, pderr, pyerr, full == 15 ? 1 : 0, full != 0 ? 1 : 0,
                empty == 15 ? 1 : 0, empty != 0 ? 1 : 0, (s.r[QC] - s.r[DC]) & 127};
    System.arraycopy(v, 0, out, 0, v.length);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    boolean reset = in[4] == 0, dclr = reset || in[5] == 0;
    long d = in[6], pd = in[7], bq = in[8], bsw = in[9], bdq = in[10];
    if (reset) {
      s.r[QR] = s.r[QC] = s.r[QOFF] = 0;
      for (int i = 0; i < 4; i++) s.r[QCNT + i] = 0;
    } else if (rise(in, prev, 0) && in[1] == 0) queue(s, bq);
    if (dclr) {
      s.r[DR] = s.r[DC] = 0;
      s.r[DOFF] = in[11];
      for (int i = 0; i < 4; i++) s.r[DCNT + i] = 0;
    } else if (rise(in, prev, 2) && in[3] == 0) dequeue(s, bdq);
    if (in[0] == 0 && in[1] == 0 && !reset) write(s, d, pd, bq, bsw);
    outputs(in, 6, s, out);
  }
}
