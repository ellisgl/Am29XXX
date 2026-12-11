package am29xxx;

/**
 * Am2914 vectored priority interrupt controller (rtl/am2914*.v). The interrupt latches are
 * level sensitive (updated on every evaluation); Am2914_CLK samples them on the clock.
 */
public class Am2914 extends Chip {
  public Am2914() {
    this("Am2914", "");
  }

  protected Am2914(String name, String prefix) {
    super(name, "CP P_n:8 LB I:4 IE_n M_in:8 S_in:3 ID_n GAR_n GE_n"
        + " | M_out:8 M_oe S_out:3 S_oe V:3 V_oe IR_n PD RD_n GAS_n GS_n SO_n");
  }

  static final int LAT = 0, INR = 1, MK = 2, ST = 3, X = 4, VCE = 5, GS = 6, IRE = 7, SO = 8;

  @Override
  protected ChipState newState() {
    return new ChipState(9);
  }

  /** Pulse-catching latches; Am2914_CLK keeps them as flip-flops instead. */
  protected boolean levelLatches() {
    return true;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] r = s.r;
    long pn = in[1], lb = in[2], ie = in[4], min = in[5], sin = in[6];
    long id = in[7], gar = in[8], ge = in[9];
    int op = ie != 0 ? -1 : (int) in[3];
    for (int pass = 0; pass < 2; pass++) {
      long rq = r[INR] & ~r[MK] & 0xFF;
      long det = rq != 0 ? 1 : 0;
      long v = rq == 0 ? 0 : 63 - Long.numberOfLeadingZeros(rq);
      long a = det != 0 && v >= r[ST] ? 1 : 0;
      long passAll = a & id;
      boolean oeM = op == 7 || op == 3;
      long mb = oeM ? r[MK] : min;
      boolean oeS = op == 6 && r[GS] == 0;
      boolean voe = op == 5 && passAll != 0;
      long gasN = voe && v == 7 ? 0 : 1;
      long clr = op == 0 || op == 1 ? 0xFF : op == 2 || op == 3 ? mb
          : op == 4 && r[VCE] != 0 ? 1L << r[X] : 0;
      long want = ~pn & 0xFF;
      long lat = lb != 0 ? want : want | (r[LAT] & ~clr);
      if (pass == 0 && rise(in, prev, 0)) {
        if (levelLatches()) r[LAT] = lat;
        long mk = r[MK];
        switch (op) {
          case 8 -> mk = 0xFF;
          case 0, 12 -> mk = 0;
          case 10 -> mk &= ~mb & 0xFF;
          case 11 -> mk |= mb;
          case 14 -> mk = mb;
          default -> { }
        }
        long st = r[ST];
        if (op == 0) st = 0;
        else if (op == 5) st = passAll != 0 ? v + 1 & 7 : 0;
        else if (op == 9) st = ge != 0 ? 0 : oeS ? r[ST] : sin;
        long gs = r[GS];
        if (op == 0) gs = gar;
        else if (op == 9) gs = ge;
        else if (op == 5) gs = gar != 0 && det == 0 || gasN == 0 || id == 0 ? 1 : 0;
        if (op == 5) r[X] = v;
        if (op == 5) r[VCE] = passAll;
        else if (op == 0 || op == 1 || op == 4) r[VCE] = 0;
        if (op == 0 || op == 15) r[IRE] = 1;
        else if (op == 13) r[IRE] = 0;
        if (op == 0 || op == 5 || op == 9) r[SO] = gasN;
        r[INR] = lat & ~clr & 0xFF;
        if (!levelLatches()) r[LAT] = lat;
        r[MK] = mk;
        r[ST] = st;
        r[GS] = gs;
        continue;
      }
      if (levelLatches()) r[LAT] = lat;
      out[0] = r[MK];
      out[1] = oeM ? 1 : 0;
      out[2] = r[ST];
      out[3] = oeS ? 1 : 0;
      out[4] = v;
      out[5] = voe ? 1 : 0;
      out[6] = passAll != 0 && r[IRE] != 0 ? 0 : 1;
      out[7] = r[GS] == 0 || a != 0 ? 1 : 0;
      out[8] = id != 0 && r[GS] != 0 && a == 0 ? 1 : 0;
      out[9] = gasN;
      out[10] = r[GS];
      out[11] = r[SO];
      return;
    }
  }
}
