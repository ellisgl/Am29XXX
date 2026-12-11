package am29xxx;

/** Am2940 DMA address generator (rtl/am2940*.v); also the Am2942 datapath. */
public class Am2940 extends Chip {
  public Am2940() {
    super("Am2940", "CP I:3 D_in:8 OEA_n ACI_n WCI_n | D_out:8 D_oe A:8 A_oe ACO_n WCO_n DONE_out");
  }

  protected Am2940(String name, String pins) {
    super(name, pins);
  }

  @Override
  protected ChipState newState() {
    return new ChipState(5);             // CR, AR, WCR, AC, WC
  }

  static final int CR = 0, AR = 1, WCR = 2, AC = 3, WC = 4;

  /** Clock the registers (on an edge). */
  static void clock(ChipState s, boolean wrCr, boolean ldAddr, boolean ldWcnt, boolean acRein,
                    boolean wcRein, boolean acCnt, boolean wcCnt, long d, long aciN, long wciN) {
    long[] r = s.r;
    long cr = r[CR], mode = cr & 3, ac = r[AC], wc = r[WC], ar = r[AR], wcr = r[WCR];
    if (ldAddr) r[AC] = d;
    else if (acRein) r[AC] = ar;
    else if (acCnt && aciN == 0) r[AC] = ((cr & 4) != 0 ? ac - 1 : ac + 1) & 0xFF;
    if (ldWcnt) r[WC] = mode == 1 ? 0 : d;
    else if (wcRein) r[WC] = mode == 1 ? 0 : wcr;
    else if (wcCnt && wciN == 0 && mode != 2) r[WC] = (mode == 0 ? wc - 1 : wc + 1) & 0xFF;
    if (wrCr) r[CR] = d & 7;
    if (ldAddr) r[AR] = d;
    if (ldWcnt) r[WCR] = d;
  }

  /** {D_out, ACO_n, WCO_n, DONE} for data mux select ysel. */
  static long[] outs(ChipState s, int ysel, long aciN, long wciN) {
    long[] r = s.r;
    long cr = r[CR], mode = cr & 3, ac = r[AC], wc = r[WC], wcr = r[WCR];
    boolean acTerm = (cr & 4) != 0 ? ac == 0 : ac == 0xFF;
    boolean wcTerm = mode == 0 ? wc == 0 : mode == 2 ? false : wc == 0xFF;
    boolean done = switch ((int) mode) {
      case 0 -> wciN != 0 ? wc == 0 : wc == 1;
      case 1 -> wciN != 0 ? wc == wcr : ((wc + 1) & 0xFF) == wcr;
      case 2 -> wc == ac;
      default -> false;
    };
    long y = switch (ysel) {
      case 0 -> 0xFF;
      case 1 -> 0xF8 | cr;
      case 2 -> wc;
      default -> ac;
    };
    return new long[] {y, aciN == 0 && acTerm ? 0 : 1, wciN == 0 && wcTerm ? 0 : 1, done ? 1 : 0};
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    int i = (int) in[1];
    if (rise(in, prev, 0))
      clock(s, i == 0, i == 5, i == 6, i == 4, i == 4, i == 7, i == 7, in[2], in[4], in[5]);
    long[] o = outs(s, i == 1 ? 1 : i == 2 ? 2 : 3, in[4], in[5]);
    out[0] = o[0];
    out[1] = i >= 1 && i <= 3 ? 1 : 0;
    out[2] = s.r[AC];
    out[3] = in[3] ^ 1;
    out[4] = o[1];
    out[5] = o[2];
    out[6] = o[3];
  }
}
