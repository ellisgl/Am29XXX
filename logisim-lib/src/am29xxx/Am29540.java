package am29xxx;

/** Am29540 programmable FFT address sequencer (rtl/am29540*.v). */
public class Am29540 extends Chip {
  static final int TLQ = 0, TYQ = 1, P = 2, B = 3, OFFC = 4, OFFR = 5;

  public Am29540() {
    this("Am29540");
  }

  protected Am29540(String name) {
    super(name, "CP TL:4 TSEL_n TSTRB_n RADIX4 PSD_n DIT SEL_n STRB_n I:2 AS:4 OE_n A_in:16"
        + " | A_out:16 A_oe ODD ITCOMP FFTCOMP");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(6);
  }

  /** Transparent set-up latches; Am29540_CLK loads them on the CP edge instead. */
  protected boolean levelLatches() {
    return true;
  }

  static long rev(long x, int w, int r) {
    long y = 0;
    for (int k = 0; k < w; k++) {
      y = y << r | (x & ((1L << r) - 1));
      x >>= r;
    }
    return y;
  }

  static long pow(long a, int e) {
    long v = 1;
    for (int k = 0; k < e; k++) v *= a;
    return v;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] g = s.r;
    int as = (int) in[10];
    long ins = in[9];
    boolean tOpen = in[2] == 0 && in[3] == 0, yOpen = in[7] == 0 && in[8] == 0;
    long ty = in[4] << 2 | in[5] << 1 | in[6];
    if (levelLatches()) {
      if (tOpen) g[TLQ] = in[1];
      if (yOpen) g[TYQ] = ty;
    }
    for (int pass = 0; pass < 2; pass++) {
      int tl = (int) g[TLQ];
      boolean radix4 = (g[TYQ] >> 2 & 1) != 0, psd = (g[TYQ] >> 1 & 1) != 0;
      boolean dit = (g[TYQ] & 1) != 0;
      int bigR = radix4 ? 4 : 2, r = radix4 ? 2 : 1;
      int lg = radix4 ? 2 * (tl / 2 + 1) : tl + 1, sc = lg / r;
      long n = 1L << lg, nb = n / bigR;
      int p = (int) Math.min(g[P], sc - 1);
      long b = g[B] & (nb - 1);
      long sp = psd ? n / pow(bigR, p + 1) : pow(bigR, p);
      long gg = b / sp, j = b % sp, c;
      if (!dit) c = psd ? j * pow(bigR, p) : rev(gg, sc - 1 - p, r) * pow(bigR, p);
      else c = psd ? rev(gg, p, r) * sp : j * n / pow(bigR, p + 1);
      int sh = 16 - lg;
      long a;
      if (as < 4) a = (gg * bigR * sp + j + as * sp) & (n - 1);
      else if (as < 8) a = (b + (as - 4) * n / bigR) & (n - 1);
      else if (as < 11) a = ((as - 7) * c << sh) & 0xFFFF;
      else if (as == 11) a = ((gg * bigR * sp + j) & (n - 1)) << sh & 0xFFFF;
      else {
        int rl = tl + 2;
        long rv = ((b >> p) << (p + 2)) | ((b & ((1L << p) - 1)) << 1);
        long d = new long[] {0, 1, 2L << p, (2L << p) + 1}[as - 12];
        a = (rv + d) & ((1L << rl) - 1) & 0xFFFF;
      }
      if (as < 8) a |= g[OFFC] & ~(n - 1) & 0xFFFF;
      else if (as >= 12) a |= g[OFFR] & ~((1L << (tl + 2)) - 1) & 0xFFFF;
      long knz = rev(b >> p, tl - p, 1) != 0 ? 1 : 0;
      long odd = (sc - 1 - p) % 2 == 0 ? 1 : 0;
      long it = b == nb - 1 ? 1 : 0;
      boolean oe = in[11] == 0;
      if (pass == 0 && rise(in, prev, 0)) {
        if (ins == 1 || ins == 2) {
          g[P] = 0;
          g[B] = 0;
          if (ins == 1) {
            g[OFFC] = 0;
            g[OFFR] = 0;
          } else {
            g[as >> 2 == 3 ? OFFR : OFFC] = oe ? a : in[12];
          }
        } else if (ins == 3) {
          if (it != 0) {
            g[B] = 0;
            g[P] = p == sc - 1 ? 0 : p + 1;
          } else {
            g[B] = b + 1;
            g[P] = p;
          }
        }
        if (!levelLatches()) {
          if (tOpen) g[TLQ] = in[1];
          if (yOpen) g[TYQ] = ty;
        }
        continue;
      }
      out[0] = a;
      out[1] = oe ? 1 : 0;
      out[2] = as >= 12 ? knz : odd;
      out[3] = it;
      out[4] = it != 0 && p == sc - 1 ? 1 : 0;
      return;
    }
  }
}
