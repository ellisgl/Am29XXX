package am29xxx;

/** Am29325 32-bit floating-point processor (rtl/am29325*.v). */
public class Am29325 extends Chip {
  public Am29325() {
    super("Am29325", "CLK I:5 IEEE RND:2 PROJ S16 ONEBUS FT0 FT1 ENR_n ENS_n ENF_n OE_n R:32 S:32"
        + " | F_out:32 F_oe_lo F_oe_hi INVALID OVERFLOW UNDERFLOW INEXACT ZERO NAN");
  }

  static final int RR = 0, RS = 1, FREG = 2, FLREG = 3, TR = 4, TS = 5;
  static final long M32 = 0xFFFFFFFFL, M52 = (1L << 52) - 1;

  @Override
  protected ChipState newState() {
    return new ChipState(6);
  }

  static int sx12(long v) {
    return (int) (v << 52 >> 52);
  }

  static int bit(long v, int i) {
    return i < 64 ? (int) (v >>> i & 1) : 0;
  }

  static boolean lowNz(long v, int n) {
    return n >= 64 ? v != 0 : n > 0 && (v & ((1L << n) - 1)) != 0;
  }

  /** Unpacked operand: {sign, x, m, zero, inf, nan, snan, resv}. */
  static long[] unpack(long w, boolean dec) {
    long e = w >>> 23 & 0xFF;
    boolean e0 = e == 0, e255 = e == 0xFF, s = (w >>> 31) != 0, f0 = (w & 0x7FFFFF) == 0;
    boolean nan = !dec && e255 && !f0;
    return new long[] {s ? 1 : 0, (e - (dec ? 129 : 127)) & 0xFFF, 1L << 23 | w & 0x7FFFFF,
                       e0 && !(dec && s) ? 1 : 0, !dec && e255 && f0 ? 1 : 0, nan ? 1 : 0,
                       nan && bit(w, 22) != 0 ? 1 : 0, dec && e0 && s ? 1 : 0};
  }

  static int up(int rnd, boolean dec, int neg, int lsb, int g, boolean rest) {
    return switch (rnd) {
      case 0 -> g != 0 && (rest || lsb != 0 || dec) ? 1 : 0;
      case 1 -> neg != 0 && (g != 0 || rest) ? 1 : 0;
      case 2 -> neg == 0 && (g != 0 || rest) ? 1 : 0;
      default -> 0;
    };
  }

  static long quiet(long w) {
    return (w >>> 23 & 0xFF) << 23 | 1L << 21 | w & 0x1FFFFF;
  }

  static int clz(long v, int w) {
    for (int i = w - 1; i >= 0; i--) if (bit(v, i) != 0) return w - 1 - i;
    return w;
  }

  /** The ALU: {F, FLAGS}. */
  static long[] alu(int op, boolean ieee, int rnd, boolean proj, long r, long s) {
    boolean dec = !ieee;
    long[] a = unpack(r, op == 6 ? false : op == 7 || dec), b = unpack(s, dec);
    final long QNAN = 0x7FA00000L, RESV = 0x80000000L;
    final int F_INV = 0b100001, F_NAN = 1, F_ZER = 2;
    boolean two = op == 3;
    int sa = two ? 0 : (int) a[0];
    long xa = two ? 1 : a[1], ma = two ? 0x800000 : a[2];
    boolean za = !two && a[3] != 0, ia = !two && a[4] != 0, na = !two && a[5] != 0;
    boolean sna = !two && a[6] != 0, ra = !two && a[7] != 0;
    boolean bz = b[3] != 0, bi = b[4] != 0, bn = b[5] != 0, bsn = b[6] != 0, br = b[7] != 0;
    int bs = (int) b[0], sb = bs ^ (op == 1 || two ? 1 : 0);
    long bx = b[1], bm = b[2];
    boolean aGe = bz || sx12(xa) > sx12(bx) || xa == bx && ma >= bm;
    boolean aBig = !za && aGe;
    int sBig = aBig ? sa : sb, sSml = aBig ? sb : sa;
    long xBig = aBig ? xa : bx, xSml = aBig ? bx : xa;
    long mBig = aBig ? ma : bz ? 0 : bm, mSml = aBig ? (bz ? 0 : bm) : za ? 0 : ma;
    long dd = (xBig - xSml) & 0xFFF;
    int d = za || bz || dd > 63 ? 63 : (int) dd;
    long bAl = (mSml << 27) >>> d;
    int bSt = d > 27 && lowNz(mSml, d - 27) ? 1 : 0;
    boolean effSub = (sBig ^ sSml) != 0;
    long sum = (effSub ? (mBig << 27) - bAl - bSt : (mBig << 27) + bAl) & M52;
    int lz = clz(sum, 52);
    long sumN = lz >= 52 ? 0 : sum << lz & M52;
    long prod = a[2] * bm;
    long mag = bit(r, 31) != 0 ? -r & M32 : r;
    int lzi = mag == 0 ? 0 : clz(mag, 32);
    long magN = mag << lzi & M32;
    boolean spec = false, idest = false;
    long sw = 0, x = 0, man = 0;
    int sf = 0, sign = 0;
    boolean sticky = false;
    int as = (int) a[0];
    long ax = a[1], am = a[2];
    switch (op) {
      case 6 -> {
        spec = true;
        if (a[5] != 0) { sw = RESV; sf = F_INV; }
        else if (a[4] != 0 || a[3] == 0 && sx12(ax) >= 127) { sw = RESV; sf = 0b010101; }
        else if (a[3] != 0) { sw = 0; sf = F_ZER; }
        else sw = (long) as << 31 | ((ax + 129) & 0xFF) << 23 | am & 0x7FFFFF;
      }
      case 7 -> {
        spec = true;
        if (a[7] != 0) { sw = QNAN; sf = F_INV; }
        else if (a[3] != 0) { sw = 0; sf = F_ZER; }
        else if (sx12(ax) < -126) { sw = (long) as << 31; sf = 0b001110; }
        else sw = (long) as << 31 | ((ax + 127) & 0xFF) << 23 | am & 0x7FFFFF;
      }
      case 4 -> {
        if (r == 0) { spec = true; sf = F_ZER; }
        else { sign = bit(r, 31); x = 31 - lzi; man = magN << 32; }
      }
      case 5 -> {
        if (a[7] != 0) { spec = true; sw = r; sf = F_NAN; }
        else if (a[5] != 0) { spec = true; sw = quiet(r); sf = F_INV; }
        else if (a[4] != 0) { spec = true; sw = QNAN; sf = F_INV; }
        else if (a[3] != 0) { spec = true; sf = F_ZER; }
        else { sign = as; x = ax; man = am << 40; idest = true; }
      }
      default -> {
        if (ra) { spec = true; sw = r; sf = F_NAN; }
        else if (br) { spec = true; sw = s; sf = F_NAN; }
        else if (na || bn) {
          spec = true; sw = na ? quiet(r) : quiet(s);
          sf = na && sna || bn && bsn ? F_INV : F_NAN;
        } else if (op == 2) {
          if (ia || bi) {
            spec = true;
            if (za || bz) { sw = QNAN; sf = F_INV; }
            else sw = (long) (sa ^ bs) << 31 | 0x7F800000L;
          } else if (za || bz) {
            spec = true; sw = (sa ^ bs) != 0 && !dec ? RESV : 0; sf = F_ZER;
          } else {
            sign = sa ^ bs;
            x = (xa + bx + bit(prod, 47)) & 0xFFF;
            man = bit(prod, 47) != 0 ? prod << 16 : (prod & ((1L << 47) - 1)) << 17;
          }
        } else {
          if (ia || bi) {
            spec = true;
            if (ia && bi && (sa != sb || proj)) { sw = QNAN; sf = F_INV; }
            else sw = (long) (ia ? sa : sb) << 31 | 0x7F800000L;
          } else if (sum == 0 && bSt == 0) {
            spec = true; sf = F_ZER;
            sw = !dec && (sa == sb ? sa != 0 : rnd == 1) ? RESV : 0;
          } else {
            sign = sBig;
            x = (xBig + 1 - lz) & 0xFFF;
            man = sumN << 12;
            sticky = bSt != 0;
          }
        }
      }
    }
    // rounding
    int gF = bit(man, 39);
    boolean restF = lowNz(man, 39) || sticky;
    long kr = (man >>> 40) + up(rnd, dec, sign, bit(man, 40), gF, restF);
    long mr = bit(kr, 24) != 0 ? 0 : kr & 0x7FFFFF;
    long xr = (x + bit(kr, 24)) & 0xFFF;
    boolean big = bit(x, 11) == 0 && x > 31, tiny = bit(x, 11) != 0 && sx12(x) < -32;
    int sh = (int) ((31 - x) & 63);
    long ip = tiny ? 0 : 32 + sh >= 64 ? 0 : man >>> (32 + sh) & M32;
    int gI = !tiny ? bit(man, 31 + sh) : 0;
    boolean restI = tiny || lowNz(man, 31 + sh);
    long imag = ip + up(rnd, dec, sign, (int) (ip & 1), gI, restI);
    boolean intOvf = big || (sign != 0 ? imag > 0x80000000L : imag > 0x7FFFFFFFL);
    long intV = sign != 0 ? -imag & M32 : imag & M32;
    int inexact = (idest ? gI != 0 || restI : gF != 0 || restF) ? 1 : 0;
    // exception
    boolean ovf = bit(xr, 11) == 0 && (dec ? xr >= 127 : xr >= 128);
    boolean unf = bit(xr, 11) != 0 && (dec ? sx12(xr) < -128 : sx12(xr) < -126);
    if (spec) return new long[] {sw, sf};
    if (idest) {
      if (intOvf) return new long[] {dec ? RESV : QNAN, F_INV};
      return new long[] {intV, inexact << 2 | (intV == 0 ? 2 : 0)};
    }
    if (ovf) return new long[] {dec ? RESV : (long) sign << 31 | 0x7F800000L, 0b010100 | (dec ? 1 : 0)};
    if (unf) return new long[] {sign != 0 && !dec ? RESV : 0, 0b001110};
    return new long[] {(long) sign << 31 | ((xr + (dec ? 129 : 127)) & 0xFF) << 23 | mr,
                       inexact << 2};
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState st) {
    long[] r = st.r;
    int i = (int) in[1];
    boolean s16 = in[5] != 0, ft0 = in[7] != 0, clk = in[0] != 0;
    long rbus = in[13], sbus = in[14];
    long[] f = null;
    for (int k = 0; k < 2; k++) {
      long rOp = ft0 ? rbus : r[RR], sOp = ft0 ? sbus : r[RS];
      long sp = (i & 8) != 0 ? r[FREG] : sOp;
      f = alu(i & 7, in[2] != 0, (int) in[3], in[4] != 0, rOp, sp);
      if (k == 0 && rise(in, prev, 0)) {
        long rin = s16 ? rbus & 0xFFFF0000L | r[TR] : rbus;
        long sin = s16 ? sbus & 0xFFFF0000L | r[TS] & 0xFFFF : in[6] != 0 ? r[TS] : sbus;
        long rd = (i & 16) != 0 ? f[0] : rin;
        if (in[9] == 0) r[RR] = rd;
        if (in[10] == 0) r[RS] = sin;
        if (in[11] == 0) {
          r[FREG] = f[0];
          r[FLREG] = f[1];
        }
        continue;
      }
      break;
    }
    if (fall(in, prev, 0)) {
      r[TR] = rbus & 0xFFFF;
      r[TS] = sbus;
    }
    boolean ft1 = in[8] != 0, oe = in[12] == 0;
    long fl = ft1 ? f[1] : r[FLREG];
    out[0] = ft1 ? f[0] : r[FREG];
    out[1] = oe && (!s16 || clk) ? 1 : 0;
    out[2] = oe && (!s16 || !clk) ? 1 : 0;
    for (int b = 0; b < 6; b++) out[3 + b] = fl >> (5 - b) & 1;
  }
}
