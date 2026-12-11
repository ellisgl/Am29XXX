package am29xxx;

import java.math.BigInteger;

/** Am29323 32-bit parallel multiplier with accumulator (rtl/am29323*.v). */
public class Am29323 extends Chip {
  public Am29323() {
    super("Am29323", "CLK X:32 Y:32 PX:4 PY:4 ENXA_n ENXB_n ENYA_n ENYB_n ENI_n ENP_n ENT_n XSEL"
        + " YSEL TCX TCY ACC0 ACC1 RND FTX FTY FTI FTP FA TSEL PSEL0 PSEL1 OE_n SLAVE P_in:32"
        + " PP_in:4 PRERR_in | P_out:32 P_oe PP_out:4 PP_oe PRERR_out PRERR_oe HDERR");
  }

  static final int XA = 0, XB = 1, YA = 2, YB = 3, IR = 4, T = 5, PRLO = 6, PRHI = 7;
  static final BigInteger M64 = BigInteger.ONE.shiftLeft(64).subtract(BigInteger.ONE);
  static final BigInteger M67 = BigInteger.ONE.shiftLeft(67).subtract(BigInteger.ONE);

  @Override
  protected ChipState newState() {
    return new ChipState(8);
  }

  static BigInteger u(long v) {
    return new BigInteger(Long.toUnsignedString(v));
  }

  static int perr(long d, long p) {
    for (int i = 0; i < 4; i++)
      if ((Long.bitCount(d >> 8 * i & 0xFF) & 1) != (p >> i & 1)) return 1;
    return 0;
  }

  static long pgen(long d) {
    long p = 0;
    for (int i = 0; i < 4; i++) p |= (long) (Long.bitCount(d >> 8 * i & 0xFF) & 1) << i;
    return p;
  }

  static long bits(BigInteger v, int lo) {
    return v.shiftRight(lo).longValue() & 0xFFFFFFFFL;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState st) {
    long[] r = st.r;
    long x = in[1], y = in[2];
    long irD = in[18] << 6 | in[17] << 5 | in[16] << 4 | in[15] << 3 | in[14] << 2 | in[13] << 1
        | in[12];
    long fa = in[23], tsel = in[24], psel = in[26] << 1 | in[25];
    for (int k = 0; k < 2; k++) {
      long ir = in[21] != 0 ? irD : r[IR];
      long xm = in[19] != 0 ? x : (ir & 1) != 0 ? r[XA] : r[XB];
      long ym = in[20] != 0 ? y : (ir & 2) != 0 ? r[YA] : r[YB];
      boolean tcx = (ir & 4) != 0, tcy = (ir & 8) != 0;
      long sx = tcx ? (int) xm : xm, sy = tcy ? (int) ym : ym;
      BigInteger prod = BigInteger.valueOf(sx).multiply(BigInteger.valueOf(sy)).and(M64);
      BigInteger pr = u(r[PRLO]).or(BigInteger.valueOf(r[PRHI]).shiftLeft(64));
      BigInteger fb;
      if ((ir & 16) == 0) fb = BigInteger.ZERO;
      else if ((ir & 32) != 0) {
        BigInteger sh = pr.shiftRight(32);
        if (pr.testBit(66)) sh = sh.or(M67.xor(BigInteger.ONE.shiftLeft(35).subtract(BigInteger.ONE)));
        fb = sh;
      } else fb = pr;
      BigInteger pe = prod;
      if ((tcx || tcy) && prod.testBit(63)) pe = pe.or(BigInteger.valueOf(7).shiftLeft(64));
      BigInteger sum = fb.add(pe).add(BigInteger.valueOf((ir >> 6 & 1) << 31)).and(M67);
      if (k == 0 && rise(in, prev, 0)) {
        long tIn = switch ((int) (tsel << 1 | fa)) {
          case 0 -> bits(pr, 0) << 1 & 0xFFFFFFFFL;
          case 1 -> bits(pr, 0);
          case 2 -> bits(pr, 31);
          default -> bits(pr, 32);
        };
        if (in[5] == 0) r[XA] = x;
        if (in[6] == 0) r[XB] = x;
        if (in[7] == 0) r[YA] = y;
        if (in[8] == 0) r[YB] = y;
        if (in[9] == 0) r[IR] = irD;
        if (in[10] == 0) {
          r[PRLO] = sum.longValue();
          r[PRHI] = sum.shiftRight(64).longValue() & 7;
        }
        if (in[11] == 0) r[T] = tIn;
        continue;
      }
      BigInteger p = in[22] != 0 ? sum : pr;
      long pm = switch ((int) psel) {
        case 1 -> fa != 0 ? bits(p, 0) : bits(p, 0) << 1 & 0xFFFFFFFFL;
        case 2 -> fa != 0 ? bits(p, 32) : bits(p, 31);
        default -> r[T];
      };
      long ppg = pgen(pm), prerr = perr(x, in[3]) | perr(y, in[4]);
      boolean pEn = psel != 3 && in[27] == 0, slave = in[28] != 0;
      boolean hd = pEn && (in[29] != pm || in[30] != ppg) || in[31] != prerr;
      long[] o = {pm, pEn && !slave ? 1 : 0, ppg, pEn && !slave ? 1 : 0, prerr, slave ? 0 : 1,
                  hd ? 1 : 0};
      System.arraycopy(o, 0, out, 0, o.length);
    }
  }
}
