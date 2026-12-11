package am29xxx;

/** Am29501 multi-port pipelined processor (rtl/am29501*.v). */
public class Am29501 extends Chip {
  public Am29501() {
    super("Am29501", "CP I:29 CIN SEIN MI:8 DIO_in:8 MIO_in:8"
        + " | DIO_out:8 DIO_oe MIO_out:8 MIO_oe COUT P_n G_n OVR ZERO SEOUT");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(6);                          // A1 A2 A3 B1 B2 B3
  }

  static int f(long i, int hi, int lo) {
    return (int) (i >> lo & ((1L << (hi - lo + 1)) - 1));
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] g = s.r;
    long i = in[1], cin = in[2], sein = in[3], mi = in[4], dioIn = in[5], mioIn = in[6];
    for (int pass = 0; pass < 2; pass++) {
      boolean dioOe = (i & 1) == 0, mioOe = (i >> 1 & 1) == 0;
      long dioOut = new long[] {g[1], g[2], g[4], g[5]}[f(i, 3, 2)];
      long di = dioOe ? dioOut : dioIn;
      int msel = f(i, 6, 4);
      int rsel = f(i, 25, 23), ssel = f(i, 28, 26);
      long r = rsel < 6 ? g[rsel] : rsel == 6 ? (sein != 0 ? 0xFF : 0) : 0;
      long sv;
      if (ssel < 6) sv = g[ssel];
      else if (ssel == 6) sv = mi;
      else if (!mioOe || msel == 6) sv = mioIn;
      else sv = msel < 6 ? g[msel] : di;
      int op = f(i, 22, 21), mode = f(i, 20, 19);
      long a, b;
      boolean bor = op == 1 || op == 3;
      switch (op) {
        case 0 -> { a = r; b = sv; }
        case 1 -> { a = r; b = ~sv & 0xFF; }
        case 2 -> { a = r; b = 0; }
        default -> { a = ~r & 0xFF; b = sv; }
      }
      long c0 = cin ^ (bor ? 1 : 0);
      long tot = a + b + c0, fv = tot & 0xFF, c8 = tot >> 8;
      long c7 = ((a & 0x7F) + (b & 0x7F) + c0) >> 7;
      long pc = (a ^ b) == 0xFF ? 1 : 0, gc = (a + b) >> 8;
      long gg = bor ? (gc == 0 && pc == 0 ? 1 : 0) : gc, pp = bor ? 1 - gc : pc;
      long cout = bor ? 1 - c8 : c8, pn = 1, gn = 1, ovr = 0;
      if (mode == 3) {
        fv = new long[] {r ^ sv, r & sv, ~r & 0xFF, r | sv}[op];
        cout = 0;
      } else {
        ovr = c7 ^ c8;
        if (mode == 0) {
          pn = 1 - pp;
          gn = 1 - gg;
        } else if (mode == 2) {
          cout = 1;
          pn = 1 - pp;
          gn = 0;
        } else {
          cout = 0;
        }
      }
      long mioOut = msel < 6 ? g[msel] : msel == 6 ? fv : di;
      long mio = mioOe ? mioOut : mioIn;
      if (pass == 0 && rise(in, prev, 0)) {
        long[][] src = {{mi, di, g[5]}, {mio, fv, g[0]}, {mi, fv, g[1]}, {mi, di, g[2]},
            {mio, fv, g[3]}, {mi, fv, g[4]}};
        long[] n = new long[6];
        for (int k = 0; k < 6; k++) {
          int sel = f(i, 8 + 2 * k, 7 + 2 * k);
          n[k] = sel == 3 ? g[k] : src[k][sel];
        }
        System.arraycopy(n, 0, g, 0, 6);
        continue;
      }
      out[0] = dioOut;
      out[1] = dioOe ? 1 : 0;
      out[2] = mioOut;
      out[3] = mioOe ? 1 : 0;
      out[4] = cout;
      out[5] = pn;
      out[6] = gn;
      out[7] = ovr;
      out[8] = fv == 0 ? 1 : 0;
      out[9] = sv >> 7;
      return;
    }
  }
}
