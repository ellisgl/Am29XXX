package am29xxx;

/** Am2904 status and shift control unit (rtl/am2904*.v). Status words are {OVR, N, C, Z}. */
public class Am2904 extends Chip {
  public Am2904() {
    super("Am2904", "CP I:13 CEu_n CEM_n EZ_n EC_n EN_n EOVR_n IZ IC IN IOVR CX OEY_n OECT_n SE_n"
        + " Y_in:4 SIO0_in SIOn_in QIO0_in QIOn_in"
        + " | Y_out:4 Y_oe CT CT_OE C0 SIO0_out SIO0_oe SIOn_out SIOn_oe QIO0_out QIO0_oe"
        + " QIOn_out QIOn_oe");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(2);             // uSR, MSR
  }

  /** Table 6 per I10-6: candidate index of SIO0, SIOn, QIO0, QIOn, MC load (4 bits each,
   *  MC 15 = none). Candidates: 0, 1, MC, MN, IC, IN^IOVR, SIO0, SIOn, QIO0, QIOn. */
  static final int[] SHIFT = {
      0xf0000, 0xf1010, 0x63000, 0xf6010, 0xf6020, 0xf6030, 0xf6000, 0x86000,
      0x68060, 0x68020, 0xf8060, 0xf6040, 0x86020, 0x86080, 0xf6050, 0xf6080,
      0x70000, 0x70101, 0xf0000, 0xf0101, 0x70009, 0x70109, 0xf0009, 0xf0109,
      0x70907, 0x70902, 0xf0907, 0xf0002, 0x70209, 0x70709, 0xf0209, 0xf0709};

  static int b(long v, int i) {
    return (int) (v >>> i & 1);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    int i = (int) in[1], lo = i & 63, i54 = i >> 4 & 3;
    long st = in[8] | in[9] << 1 | in[10] << 2 | in[11] << 3;
    boolean se = in[15] == 0;
    int sh = SHIFT[i >> 6 & 31];
    if (rise(in, prev, 0)) {
      long u = s.r[0], m = s.r[1];
      long[] cand = cand(in, m);
      if (in[2] == 0) {                                 // uSR, Table 1
        long d = st;
        if (lo == 0 || lo == 2) d = m;
        else if (lo == 1) d = 15;
        else if (lo == 3) d = 0;
        else if (lo == 6 || lo == 7) d = st | u & 8;
        else if (lo == 030 || lo == 031 || lo == 050 || lo == 051 || lo == 070 || lo == 071)
          d = st ^ 2;
        else if (lo >> 3 == 1) d = u & ~(1L << (lo >> 1 & 3)) | (long) (lo & 1) << (lo >> 1 & 3);
        s.r[0] = d;
      }
      long d = st;                                      // MSR, Table 2
      switch (lo) {
        case 0 -> d = in[16];
        case 1 -> d = 15;
        case 2 -> d = u;
        case 3 -> d = 0;
        case 5 -> d = ~m & 15;
        case 4 -> d = st & 5 | (m >> 3 & 1) << 1 | (m >> 1 & 1) << 3;
        case 010, 011, 030, 031, 050, 051, 070, 071 -> d = st ^ 2;
        default -> { }
      }
      long en = in[3] != 0 ? 0 : ~(in[4] | in[5] << 1 | in[6] << 2 | in[7] << 3) & 15;
      long nm = m & ~en | d & en;
      int src = sh >> 16 & 15;
      if (src != 15 && se) nm = nm & ~2 | cand[src] << 1;
      s.r[1] = nm;
    }
    long u = s.r[0], m = s.r[1];
    long sel = i54 < 2 ? u : i54 == 2 ? m : st;
    out[0] = sel;                                       // Y, Table 3
    out[1] = in[13] == 0 && lo != 0 ? 1 : 0;
    int z = b(sel, 0), c = b(sel, 1), n = b(sel, 2), v = b(sel, 3), t;
    switch (i >> 1 & 7) {                               // CT, Table 4
      case 0 -> t = (n ^ v) | z;
      case 1 -> t = n ^ v;
      case 2 -> t = z;
      case 3 -> t = v;
      case 4 -> t = i54 == 3 ? (c ^ 1) | z : c | z;
      case 5 -> t = c;
      case 6 -> t = (c ^ 1) | z;
      default -> t = i54 == 0 ? (int) in[10] ^ b(m, 2) : n;
    }
    out[2] = t ^ (i & 1);
    out[3] = in[14] ^ 1;
    int sel12 = i >> 11 & 3;                            // C0, Table 7
    out[4] = sel12 < 2 ? sel12 : sel12 == 2 ? in[12]
        : b(b(i, 5) != 0 ? m : u, 1) ^ (b(i, 3) & ~b(i, 2) & ~b(i, 1) & 1);
    long[] cand = cand(in, m);                          // shift linkage, Table 6
    boolean up = b(i, 10) != 0;
    for (int k = 0; k < 4; k++) {
      out[5 + 2 * k] = cand[sh >> 4 * k & 15];
      boolean right = k == 0 || k == 2;                 // SIO0, QIO0 drive on up shifts
      out[6 + 2 * k] = se && right == up ? 1 : 0;
    }
  }

  static long[] cand(long[] in, long m) {
    return new long[] {0, 1, m >> 1 & 1, m >> 2 & 1, in[9], in[10] ^ in[11], in[17], in[18],
                       in[19], in[20], 0, 0, 0, 0, 0, 0};
  }
}
