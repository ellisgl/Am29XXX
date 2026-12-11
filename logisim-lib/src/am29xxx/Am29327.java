package am29xxx;

import java.math.BigInteger;

/**
 * Am29327 double-precision floating-point processor (rtl/am29327*.v). Values wider than 64 bits
 * (the 112-bit product, the 128-bit fraction paths) are BigIntegers; the clocked pipeline
 * registers of the ALU are kept as fields of the state.
 */
public class Am29327 extends Chip {
  public Am29327() {
    super("Am29327", "CLK R:32 S:32 SDR SDS ENR_n ENS_n ENF_n ENRF_n ENI_n PSEL:4 QSEL:4 TSEL:4"
        + " RM:3 I:14 SDF RFSEL:3 FSEL OEF_n OES_n SLAVE F_in:32 FL_in:7"
        + " | F_out:32 F_oe FL_out:7 FL_oe MSERR");
  }

  // state: registers, then the ALU's first pipeline stage (instruction, unpacked P and Q,
  // product) and its second (the operation's result bundle)
  static final int MODE = 0, PSEL = 1, QSEL = 2, TSEL = 3, RM = 4, IR = 5, SDF = 6, RQ = 7,
      RDBL = 8, SQ = 9, SDBL = 10, RTN = 11, STN = 12, RTP = 13, STP = 14, FREG = 15, STAT = 16,
      ABV = 17, ABINS = 18, ABPH = 19, ABPL = 20, ABP = 21, ABQ = ABP + 10, BC = ABQ + 10,
      NREG = BC + 29;

  @Override
  protected ChipState newState() {
    return new ChipState(NREG, 8, 8);    // register file words and their double flags
  }

  // ---------------------------------------------------------------- helpers
  static final BigInteger ONE = BigInteger.ONE, ZERO = BigInteger.ZERO;

  static BigInteger u(long v) {
    BigInteger b = BigInteger.valueOf(v & Long.MAX_VALUE);
    return v < 0 ? b.setBit(63) : b;
  }

  static BigInteger mask(int n) {
    return ONE.shiftLeft(n).subtract(ONE);
  }

  static BigInteger of(long hi, long lo) {
    return u(hi).shiftLeft(64).or(u(lo));
  }

  static long hi(BigInteger v) {
    return v.shiftRight(64).longValue();
  }

  static long sx14(long v) {
    return v << 50 >> 50;
  }

  static int bit(long v, int i) {
    return i < 64 && i >= 0 ? (int) (v >>> i & 1) : 0;
  }

  static int bit(BigInteger v, int i) {
    return v.testBit(i) ? 1 : 0;
  }

  static long shl(long v, int n) {
    return n >= 64 ? 0 : v << n;
  }

  static long shr(long v, int n) {
    return n >= 64 ? 0 : v >>> n;
  }

  static int up(int rm, int s, int lsb, int g, int st) {
    return switch (rm) {
      case 0 -> g & (st | lsb);
      case 1 -> s & (g | st);
      case 2 -> (s ^ 1) & (g | st);
      case 4 -> g;
      case 5 -> g | st;
      default -> 0;
    };
  }

  // ---------------------------------------------------------------- unpack
  static final int CLS = 0, SIGN = 1, E = 2, M = 3, SNAN = 4, NANF = 5, TEXP = 6, IBME = 7,
      OW = 8, DBL = 9;

  static long[] unpack(long w, boolean dbl, int fmt) {
    long cls = 1, snan = 0, nanf = 0, raw = 0, eb = 0, texp = 0;
    boolean norm = false;
    long e8 = w >>> 55 & 0xFF, e11 = w >>> 52 & 0x7FF, f23 = w >>> 32 & 0x7FFFFF;
    long f52 = w & ((1L << 52) - 1);
    switch (fmt) {
      case 0 -> {
        if (!dbl) {
          texp = e8 - 127;
          if (e8 == 0xFF) {
            cls = f23 == 0 ? 2 : 3;
            snan = bit(w, 54) ^ 1;
            nanf = f23 << 29;
          } else if (e8 == 0) {
            if (f23 == 0) cls = 0;
            raw = f23 << 32;
            eb = -126;
            norm = true;
          } else {
            raw = 1L << 55 | f23 << 32;
            eb = texp;
          }
        } else {
          texp = e11 - 1023;
          if (e11 == 0x7FF) {
            cls = f52 == 0 ? 2 : 3;
            snan = bit(w, 51) ^ 1;
            nanf = f52;
          } else if (e11 == 0) {
            if (f52 == 0) cls = 0;
            raw = f52 << 3;
            eb = -1022;
            norm = true;
          } else {
            raw = 1L << 55 | f52 << 3;
            eb = texp;
          }
        }
      }
      case 1, 2 -> {
        if (!dbl || fmt == 1) {
          texp = e8 - 128;
          raw = dbl ? 1L << 55 | w & ((1L << 55) - 1) : 1L << 55 | f23 << 32;
          if (e8 == 0) cls = bit(w, 63) != 0 ? 4 : 0;
        } else {
          texp = e11 - 1024;
          raw = 1L << 55 | f52 << 3;
          if (e11 == 0) cls = bit(w, 63) != 0 ? 4 : 0;
        }
        eb = texp - 1;
      }
      default -> {
        texp = (w >>> 56 & 0x7F) - 64;
        raw = dbl ? w & ((1L << 56) - 1) : (w >>> 32 & 0xFFFFFF) << 32;
        if (raw == 0) cls = 0;
        eb = (texp << 2) - 1;
        norm = true;
      }
    }
    int lz = 0;
    if (norm && raw != 0) lz = Long.numberOfLeadingZeros(raw) - 8;
    long m = raw << lz & ((1L << 56) - 1);
    return new long[] {cls, bit(w, 63), sx14(eb - lz), m, snan, nanf, sx14(texp),
                       w >>> 56 & 0x7F, dbl ? w : w >>> 32, dbl ? 1 : 0};
  }

  // ---------------------------------------------------------------- adder
  /** {s, E, F(BigInteger), z}. */
  static Object[] adder(int as, long ae, BigInteger am, boolean az, int bs, long be,
                        BigInteger bm, boolean bz) {
    boolean swap = be > ae;
    int hs = swap ? bs : as, ls = swap ? as : bs;
    long he = swap ? be : ae;
    BigInteger hm = swap ? bm : am, lm = swap ? am : bm;
    long d = sx14(swap ? be - ae : ae - be);
    int sh = d > 127 ? 127 : (int) (d & 127);
    BigInteger ext = lm.shiftLeft(131).shiftRight(sh);
    BigInteger wa = hm.shiftLeft(3);
    int stk = ext.testBit(128) || ext.and(mask(128)).signum() != 0 ? 1 : 0;
    BigInteger wb = ext.shiftRight(129).shiftLeft(1).or(BigInteger.valueOf(stk));
    BigInteger m117 = mask(117);
    BigInteger sum = ((hs ^ ls) != 0 ? wa.subtract(wb) : wa.add(wb)).and(m117);
    int s = hs;
    if (sum.testBit(116)) {
      sum = sum.negate().and(m117);
      s = ls;
    }
    BigInteger s116 = sum.and(mask(116));
    int lz = s116.signum() == 0 ? 0 : 115 - (s116.bitLength() - 1);
    BigInteger f = s116.shiftLeft(lz).and(mask(116)).shiftLeft(12);
    long e = sx14(he + 1 - lz);
    boolean z = s116.signum() == 0;
    if (az && !bz) {
      s = bs; e = be; f = bm.shiftLeft(16); z = false;
    } else if (bz && !az) {
      s = as; e = ae; f = am.shiftLeft(16); z = false;
    } else if (az && bz) z = true;
    return new Object[] {s, e, f, z};
  }

  // ---------------------------------------------------------------- int_round
  /** {m(65 bits, BigInteger), inexact, big}. */
  static Object[] intRound(int s, long e, long sig, int rm) {
    boolean big = e > 63;
    int sh = e < -128 ? 255 : (int) ((127 - (e & 0xFF)) & 0xFF);
    BigInteger ext = u(sig).shiftLeft(200).shiftRight(sh);
    int g = bit(ext, 127), st = ext.and(mask(127)).signum() != 0 ? 1 : 0;
    int upv = up(rm, s, bit(ext, 128), g, st);
    BigInteger m = ext.shiftRight(128).and(mask(64)).add(BigInteger.valueOf(upv));
    return new Object[] {m, (g | st) != 0, big};
  }

  // ---------------------------------------------------------------- int_unit
  static BigInteger chs(BigInteger v, int c) {
    return switch (c) {
      case 0 -> v;
      case 1 -> v.negate();
      case 2 -> v.abs();
      default -> v.abs().negate();
    };
  }

  static boolean fits(BigInteger v, boolean d) {
    int n = d ? 63 : 31;
    return v.compareTo(ONE.shiftLeft(n).negate()) >= 0 && v.compareTo(ONE.shiftLeft(n)) < 0;
  }

  /** {w, fl}. */
  static long[] intUnit(int ins, int rm, boolean isd, int m11, int m12, int m13, long p, long q,
                        long t, BigInteger prod, int pneg) {
    int op = ins & 31, sp = ins >> 12 & 3, sq = ins >> 10 & 3, st = ins >> 8 & 3, sf = ins >> 6 & 3;
    BigInteger pv = BigInteger.valueOf(p), qv = BigInteger.valueOf(q), tv = BigInteger.valueOf(t);
    boolean vf = false, cf = false, takep = false;
    long res = 0;
    BigInteger v;
    int fl = 0;
    switch (op) {
      case 0 -> {
        v = chs(pv, sp);
        BigInteger ref = sq == 2 ? pv : tv;
        if ((sq & 2) != 0) v = ref.signum() < 0 ? chs(v, 3) : chs(v, 2);
        else v = chs(v, sf);
        vf = !fits(v, isd);
        res = v.longValue();
      }
      case 1, 3 -> {
        BigInteger pa = (sp & 2) != 0 ? pv.abs() : pv, ta = (st & 2) != 0 ? tv.abs() : tv;
        long a = pa.longValue(), c = ta.longValue();
        int ca = sp & 1, cc = st & 1;
        long an = ca != 0 ? ~a : a, cn = cc != 0 ? ~c : c;
        if (isd) cf = u(an).add(u(cn)).add(BigInteger.valueOf(ca + cc)).testBit(64);
        else cf = ((an & 0xFFFFFFFFL) + (cn & 0xFFFFFFFFL) + ca + cc >>> 32 & 1) != 0;
        v = chs(pv, sp).add(chs(tv, st));
        if (op == 1) v = chs(v, sf);
        vf = !fits(v, isd);
        res = v.longValue();
      }
      case 2 -> {
        BigInteger mag = m12 != 0 ? prod.shiftLeft(1) : prod, mq;
        if (m13 != 0) {
          int k = isd ? 64 : 32;
          mq = mag.shiftRight(k);
          int g = bit(mag, k - 1), sticky = mag.and(mask(k - 1)).signum() != 0 ? 1 : 0;
          mq = mq.add(BigInteger.valueOf(up(rm, pneg, bit(mq, 0), g, sticky)));
        } else mq = mag;
        boolean ovf;
        if (m11 != 0) {
          BigInteger lim = ONE.shiftLeft(isd ? 63 : 31);
          ovf = pneg != 0 ? mq.compareTo(lim) > 0 : mq.compareTo(lim.subtract(ONE)) > 0;
        } else ovf = pneg != 0 && mq.signum() != 0 || mq.shiftRight(isd ? 64 : 32).signum() != 0;
        vf = ovf;
        res = pneg != 0 ? -mq.longValue() : mq.longValue();
      }
      case 4, 5 -> {
        BigInteger a = chs(pv, sp), b = chs(tv, st).negate();
        takep = a.compareTo(b) >= 0;
        if (op == 4) v = takep ? a : b;
        else v = takep ? a.negate() : chs(tv, st);
        BigInteger ref = sq == 2 ? pv : tv;
        if ((sq & 2) != 0) v = ref.signum() < 0 ? chs(v, 3) : chs(v, 2);
        else v = chs(v, sf);
        res = v.longValue();
      }
      case 16 -> res = p | t;
      case 17 -> res = p & t;
      case 18 -> res = p ^ t;
      case 19, 20 -> {
        long a = isd ? p : p & 0xFFFFFFFFL;
        int lim = isd ? 64 : 32;
        if (q >= 0) {
          int sh = q > lim ? lim : (int) (q & 127);
          res = shl(a, sh);
          if (!isd) res &= 0xFFFFFFFFL;
          BigInteger wide = BigInteger.valueOf(isd ? p : (int) p).shiftLeft(sh);
          if (op == 20)
            vf = !wide.equals(BigInteger.valueOf(isd ? res : (int) res));
        } else {
          long qn = -q;
          int sh = qn > lim || qn < 0 ? lim : (int) (qn & 127);
          if (op == 19) res = shr(a, sh);
          else if (isd) res = sh >= 64 ? p >> 63 : p >> sh;
          else res = (sh >= 32 ? (int) p >> 31 : (int) p >> sh) & 0xFFFFFFFFL;
        }
      }
      case 21 -> {
        BigInteger cat = isd ? of(p, t) : u((p & 0xFFFFFFFFL) << 32 | t & 0xFFFFFFFFL);
        int lim = isd ? 128 : 64;
        if (q >= 0) {
          int fsh = q > lim ? lim : (int) (q & 255);
          BigInteger fun = cat.shiftLeft(fsh);
          res = isd ? fun.shiftRight(64).longValue() : fun.shiftRight(32).longValue() & 0xFFFFFFFFL;
        } else {
          long qn = -q;
          int fsh = qn > lim || qn < 0 ? lim : (int) (qn & 255);
          BigInteger fun = cat.shiftRight(fsh);
          res = isd ? fun.longValue() : fun.longValue() & 0xFFFFFFFFL;
        }
      }
      default -> res = 0;
    }
    if (!isd) res &= 0xFFFFFFFFL;
    long w = isd ? res : res << 32 | res;
    if (op <= 5 || op >= 16 && op <= 21) {
      fl |= (isd ? bit(res, 63) : bit(res, 31)) << 6;
      fl |= (res == 0 ? 1 : 0) << 5;
    }
    switch (op) {
      case 0, 2, 20 -> fl = fl & ~4 | (vf ? 4 : 0);
      case 1 -> fl = fl & ~5 | (vf ? 4 : 0) | (cf ? 1 : 0);
      case 3 -> {
        BigInteger a = chs(pv, sp), b = chs(tv, st).negate();
        int c = a.compareTo(b);
        fl = fl & ~0x3D | (c == 0 ? 32 : 0) | (c > 0 ? 16 : 0) | (c < 0 ? 8 : 0) | (vf ? 4 : 0)
            | (cf ? 1 : 0);
      }
      case 4, 5 -> fl = fl & ~8 | (takep ? 0 : 8);
      default -> { }
    }
    return new long[] {w, fl};
  }

  // ---------------------------------------------------------------- operation
  // the result bundle (the ALU's second pipeline stage): index of each field
  static final int FIN = 0, FW = 1, FFL = 2, SPEC = 3, SW = 4, VS = 5, VE = 6, VFH = 7, VFL = 8,
      VZ = 9, VZS = 10, VZE = 11, VZEOK = 12, FX = 13, FV = 14, FR = 15, FI = 16, CMP = 17, W = 18,
      RFMT = 19, OP = 20, INT = 21, PDBL = 22, PRM = 23, CSF = 24, CSQ = 25, SGNP = 26, SGNT = 27,
      NPATH = 28;

  static long chs1(long s, int c) {
    return c == 0 ? s : c == 1 ? s ^ 1 : c & 1;
  }

  static long infw(long s, boolean d) {
    return d ? s << 63 | 0x7FFL << 52 : s << 31 | 0xFFL << 23;
  }

  static long nanw(long s, boolean d, long f) {
    return d ? s << 63 | 0x7FFL << 52 | f | 1L << 51 : s << 31 | 0xFFL << 23 | (f >>> 29 | 0x400000);
  }

  static long bigw(long s, boolean d) {
    return d ? s << 63 | Long.MAX_VALUE : s << 31 | 0x7FFFFFFFL;
  }

  static int clz64(long v) {
    return v == 0 ? 0 : Long.numberOfLeadingZeros(v);
  }

  static long[] operation(int ins, int rm, int sdf, int fmt, int alt, int m4, int m5, long[] pu,
                          long[] qu, long[] tu, BigInteger prod, long iw, long ifl) {
    long[] c = new long[NPATH];
    int op = ins & 31;
    boolean isint = (ins & 32) != 0;
    int sp = ins >> 12 & 3, sq = ins >> 10 & 3, st = ins >> 8 & 3;
    boolean dbl = sdf == 0;
    int pc = (int) pu[CLS], qc = (int) qu[CLS], tc = (int) tu[CLS];
    long ps = pu[SIGN], qs = qu[SIGN], ts = tu[SIGN];
    long pe = pu[E], qe = qu[E], te = tu[E];
    long pm = pu[M], tm = tu[M];
    boolean pdbl = pu[DBL] != 0, qdbl = qu[DBL] != 0, tdbl = tu[DBL] != 0;
    long pow = pu[OW], qow = qu[OW], tow = tu[OW];
    long gp = pc == 4 ? ps : chs1(ps, sp), gq = qc == 4 ? qs : chs1(qs, sq);
    long gt = tc == 4 ? ts : chs1(ts, st);
    long defnan = dbl ? 0x7FF8000000000000L : 0x7FC00000L;
    long resv = dbl ? 0x8000000000000000L : 0x80000000L;
    BigInteger psig = prod.testBit(111) ? prod : prod.and(mask(111)).shiftLeft(1);
    long pqe = sx14(pe + qe + bit(prod, 111));
    boolean pz = pc == 0 || qc == 0;
    long pqs = gp ^ gq;
    boolean mac = op == 8;
    Object[] add = adder((int) (mac ? pqs : gp), mac ? pqe : pe,
                         mac ? psig : u(pm).shiftLeft(56), mac ? pz : pc == 0,
                         (int) gt, te, u(tm).shiftLeft(56), tc == 0);
    boolean qibm = fmt == 3;
    long kq = sx14(qibm ? qu[TEXP] << 2 : qu[TEXP]);
    long ie = sx14(te + (op == 7 ? kq : 0));
    Object[] ir = intRound((int) ts, ie, tm, rm);
    BigInteger im = (BigInteger) ir[0];
    boolean iinex = (Boolean) ir[1], ibig = (Boolean) ir[2];
    BigInteger kp = pc == 0 ? ZERO : pc == 2 ? ONE.shiftLeft(70)
        : BigInteger.valueOf((pe ^ 0x2000) & 0x3FFF).shiftLeft(56).or(u(pm));
    BigInteger kt = tc == 0 ? ZERO : tc == 2 ? ONE.shiftLeft(70)
        : BigInteger.valueOf((te ^ 0x2000) & 0x3FFF).shiftLeft(56).or(u(tm));
    long nT = gt ^ 1;
    boolean bothz = kp.signum() == 0 && kt.signum() == 0;
    int kc = kp.compareTo(kt);
    boolean ge = bothz || gp == 0 && nT != 0 || gp == 0 && nT == 0 && kc >= 0
        || gp != 0 && nT != 0 && kc <= 0;
    boolean eq = bothz || gp == nT && kc == 0;
    boolean fin = false, spec = false, vz = false, vzeOk = false, fx = false, fv = false;
    boolean fr, fi, wf = false;
    long fw = 0, ffl = 0, sw = 0, vs = 0, vE = 0, vzs = 0, vze = 0, cmp = 0;
    BigInteger vF = ZERO;
    int rfmt = fmt;
    boolean usedP = op <= 5 || op == 8 || op == 10, usedQ = op == 2 || op == 8;
    boolean usedT = op == 1 || op == 3 || op == 4 || op == 5 || op == 8 || op == 9;
    long gpx = op == 10 ? ps : gp, gtx = op == 9 ? ts : gt;
    if (usedP && pc == 3) { spec = true; sw = nanw(gpx, dbl, pu[NANF]); }
    else if (usedP && pc == 4) { spec = true; sw = pdbl == dbl ? pow : resv; }
    else if (usedQ && qc == 3) { spec = true; sw = nanw(gq, dbl, qu[NANF]); }
    else if (usedQ && qc == 4) { spec = true; sw = qdbl == dbl ? qow : resv; }
    else if (usedT && tc == 3) { spec = true; sw = nanw(gtx, dbl, tu[NANF]); }
    else if (usedT && tc == 4) { spec = true; sw = tdbl == dbl ? tow : resv; }
    fr = spec;
    fi = usedP && pc == 3 && pu[SNAN] != 0 || usedQ && qc == 3 && qu[SNAN] != 0
        || usedT && tc == 3 && tu[SNAN] != 0;
    if (op == 24) {
      fin = true;
      fw = pdbl ? pow : pow << 32 | pow & 0xFFFFFFFFL;
      ffl = (long) bit(fw, 63) << 6;
      spec = false;
    } else if (op == 31) {
      fin = true;
      spec = false;
    } else if (isint && op != 6 && op != 7) {
      fin = true;
      fw = iw;
      ffl = ifl;
      spec = false;
    } else if (isint) {
      spec = false; fr = false; fi = false;
      long mag = tow < 0 ? -tow : tow;
      if (!tdbl) mag = bit(tow, 31) != 0 ? -tow & 0xFFFFFFFFL : tow & 0xFFFFFFFFL;
      int lz = clz64(mag);
      vs = tdbl ? bit(tow, 63) : bit(tow, 31);
      vz = mag == 0;
      vF = u(mag << lz).shiftLeft(64);
      vE = sx14(63 - lz + (op == 7 ? kq : 0));
    } else if (op > 12) {
      fin = true;
      spec = false;
    } else switch (op) {
      case 0 -> {
        if (!spec) {
          if (pc == 2) { spec = true; sw = infw(gp, dbl); }
          else { vs = gp; vE = pe; vF = u(pm).shiftLeft(72); vz = pc == 0; vzs = gp; }
        }
      }
      case 1, 3 -> {
        if (op == 3) {
          if (pc >= 3 || tc >= 3) cmp = 1;
          else cmp = (eq ? 8 : 0) | (ge && !eq ? 4 : 0) | (!ge ? 2 : 0);
        }
        if (!spec) {
          if (pc == 2 || tc == 2) {
            spec = true;
            if (pc == 2 && tc == 2 && (gp != gt || m5 == 0)) { fi = true; fr = true; sw = defnan; }
            else sw = infw(pc == 2 ? gp : gt, dbl);
          } else {
            vs = (Integer) add[0]; vE = (Long) add[1]; vF = (BigInteger) add[2];
            vz = (Boolean) add[3];
            vzs = pc == 0 && tc == 0 && gp == gt ? gp : rm == 1 ? 1 : 0;
            vze = Math.max(pu[IBME], tu[IBME]);
            vzeOk = fmt == 3;
          }
        }
      }
      case 2, 8 -> {
        if (!spec) {
          if ((pc == 2 || qc == 2) && pz) { spec = true; fi = true; fr = true; sw = defnan; }
          else if (op == 2) {
            if (pc == 2 || qc == 2) { spec = true; sw = infw(pqs, dbl); }
            else { vs = pqs; vE = pqe; vF = psig.shiftLeft(16); vz = pz; vzs = pqs; }
          } else if ((pc == 2 || qc == 2) && tc == 2 && (pqs != gt || m5 == 0)) {
            spec = true; fi = true; fr = true; sw = defnan;
          } else if (pc == 2 || qc == 2 || tc == 2) {
            spec = true;
            sw = infw(pc == 2 || qc == 2 ? pqs : gt, dbl);
          } else {
            vs = (Integer) add[0]; vE = (Long) add[1]; vF = (BigInteger) add[2];
            vz = (Boolean) add[3];
            vzs = pz && tc == 0 && pqs == gt ? pqs : rm == 1 ? 1 : 0;
          }
        }
      }
      case 4, 5 -> {
        if (!spec) {
          wf = !ge;
          long sgP = op == 4 ? gp : gp ^ 1, sgT = op == 4 ? gt ^ 1 : gt;
          if (ge) { vs = sgP; vE = pe; vF = u(pm).shiftLeft(72); vz = pc == 0; vzs = sgP; }
          else { vs = sgT; vE = te; vF = u(tm).shiftLeft(72); vz = tc == 0; vzs = sgT; }
          if ((ge ? pc : tc) == 2) { spec = true; sw = infw(ge ? sgP : sgT, dbl); }
        }
      }
      case 6, 7 -> {
        fin = true; spec = false; fr = false; fi = false;
        long tw = 0;
        if (tc >= 2) {
          fi = true;
          fv = tc == 2;
          fr = tc != 2;
          tw = tc == 2 && ts == 0 ? (dbl ? Long.MAX_VALUE : 0x7FFFFFFFL)
              : (dbl ? 0x8000000000000000L : 0x80000000L);
        } else if (tc == 1) {
          BigInteger lim = ONE.shiftLeft(dbl ? 63 : 31);
          boolean ovf = ibig || (ts != 0 ? im.compareTo(lim) > 0 : im.compareTo(lim.subtract(ONE)) > 0);
          if (ovf) {
            fv = true;
            fi = true;
            tw = ts != 0 ? (dbl ? 0x8000000000000000L : 0x80000000L)
                : (dbl ? Long.MAX_VALUE : 0x7FFFFFFFL);
          } else {
            fx = iinex;
            tw = ts != 0 ? -im.longValue() : im.longValue();
          }
        }
        if (!dbl) tw &= 0xFFFFFFFFL;
        fw = dbl ? tw : tw << 32 | tw;
        ffl = (long) (dbl ? bit(tw, 63) : bit(tw, 31)) << 6 | (tw == 0 ? 32 : 0) | (fx ? 16 : 0)
            | (fv ? 4 : 0);
        if (fmt != 3) ffl |= (fr ? 2 : 0) | (fi ? 1 : 0);
      }
      case 9 -> {
        if (!spec) {
          if (tc == 2) { spec = true; sw = infw(ts, dbl); }
          else if (tc == 0) { vz = true; vzs = ts; }
          else if (te >= 55) { vs = ts; vE = te; vF = u(tm).shiftLeft(72); }
          else {
            fx = iinex;
            long m65 = im.longValue();
            int lzm = clz64(m65);
            vs = ts;
            vz = m65 == 0;
            vzs = ts;
            vF = u(m65 << lzm).shiftLeft(64);
            vE = 63 - lzm;
          }
        }
      }
      case 10 -> {
        if (!spec) {
          if (pc == 0) {
            spec = true;
            fi = true;
            if (fmt == 0) sw = infw(ps, dbl);
            else if (fmt == 3) sw = bigw(ps, dbl);
            else { fr = true; sw = resv; }
          } else if (pc == 2) {
            spec = true;
            sw = dbl ? ps << 63 : ps << 31;
          } else {
            vs = ps; vE = sx14(-pe - 1); vF = BigInteger.valueOf(3).shiftLeft(126);
          }
        }
      }
      default -> {
        rfmt = op == 11 ? alt : fmt;
        if (tc >= 3) {
          spec = true;
          fr = true;
          if (rfmt == 0 && tc == 3) { fi = tu[SNAN] != 0; sw = nanw(ts, dbl, tu[NANF]); }
          else if ((rfmt == 1 || rfmt == 2) && tc == 4) sw = resv;
          else {
            fi = true;
            sw = rfmt == 0 ? defnan : rfmt == 3 ? bigw(0, dbl) : resv;
          }
        } else if (tc == 2) {
          spec = true;
          if (rfmt == 0) sw = infw(ts, dbl);
          else {
            fv = true;
            fx = true;
            if (m4 != 0 || rfmt == 3) sw = bigw(ts, dbl);
            else { fr = true; sw = resv; }
          }
        } else {
          vs = ts; vE = te; vF = u(tm).shiftLeft(72); vz = tc == 0; vzs = ts;
        }
      }
    }
    c[FIN] = fin ? 1 : 0; c[FW] = fw; c[FFL] = ffl; c[SPEC] = spec ? 1 : 0; c[SW] = sw;
    c[VS] = vs; c[VE] = vE; c[VFH] = hi(vF); c[VFL] = vF.longValue(); c[VZ] = vz ? 1 : 0;
    c[VZS] = vzs; c[VZE] = vze; c[VZEOK] = vzeOk ? 1 : 0; c[FX] = fx ? 1 : 0; c[FV] = fv ? 1 : 0;
    c[FR] = fr ? 1 : 0; c[FI] = fi ? 1 : 0; c[CMP] = cmp; c[W] = wf ? 1 : 0; c[RFMT] = rfmt;
    c[OP] = op; c[INT] = isint ? 1 : 0; c[PDBL] = dbl ? 1 : 0; c[PRM] = rm; c[CSF] = ins >> 6 & 3;
    c[CSQ] = sq; c[SGNP] = ps; c[SGNT] = ts;
    return c;
  }

  // ---------------------------------------------------------------- renormalize
  /** {r, fx, fu, fv, fr}. */
  static long[] renormalize(long s, long e, BigInteger f, boolean z, long zs, long ze,
                            boolean zeOk, int fmt, boolean dbl, int rm, int m4, int m6, int m7,
                            int m8, int m9) {
    boolean ieee = fmt == 0, trap = ieee && m6 != 0;
    long sbit = dbl ? s << 63 : s << 31;
    long wrapb = dbl ? 1536 : 192;
    int p, fb, eb;
    long bias, emin, emax;
    switch (fmt << 1 | (dbl ? 1 : 0)) {
      case 0 -> { p = 24; fb = 23; eb = 8; bias = 127; emin = -126; emax = 127; }
      case 1 -> { p = 53; fb = 52; eb = 11; bias = 1023; emin = -1022; emax = 1023; }
      case 3 -> { p = 56; fb = 55; eb = 8; bias = 129; emin = -128; emax = 126; }
      case 5 -> { p = 53; fb = 52; eb = 11; bias = 1025; emin = -1024; emax = 1022; }
      case 2, 4 -> { p = 24; fb = 23; eb = 8; bias = 129; emin = -128; emax = 126; }
      case 6 -> { p = 24; fb = 24; eb = 7; bias = 64; emin = 0; emax = 0; }
      default -> { p = 56; fb = 56; eb = 7; bias = 64; emin = 0; emax = 0; }
    }
    long emask = (1L << eb) - 1, fmask = (1L << fb) - 1;
    long largest = sbit | (emask - (ieee ? 1 : 0)) << fb | fmask;
    boolean fx = false, fu = false, fv = false, fr = false;
    BigInteger m128 = mask(128);
    long kept = hi(f) >>> (64 - p);
    BigInteger rest = f.shiftLeft(p).and(m128);
    int g = bit(rest, 127), st = rest.and(mask(127)).signum() != 0 ? 1 : 0;
    boolean inex = (g | st) != 0;
    long mr = kept + up(rm, (int) s, (int) (kept & 1), g, st);
    int carry = bit(mr, p & 63);
    long xr = sx14(e + carry);
    long mant = carry != 0 ? 1L << (p - 1) : mr;
    long d2 = emin - e;
    int sh2 = d2 > 255 ? 255 : (int) (d2 & 0xFF);
    BigInteger ext2 = f.shiftLeft(128).shiftRight(sh2);
    long kept2 = ext2.shiftRight(192).longValue() >>> (64 - p);
    BigInteger rest2 = ext2.shiftRight(128).shiftLeft(p).and(m128);
    int g2 = bit(rest2, 127);
    int st2 = rest2.and(mask(127)).signum() != 0 || ext2.and(m128).signum() != 0 ? 1 : 0;
    boolean inex2 = (g2 | st2) != 0;
    long rd = kept2 + up(rm, (int) s, (int) (kept2 & 1), g2, st2);
    long k = sx14((e >> 2) + 1);
    BigInteger m131 = mask(131);
    BigInteger hx = f.shiftLeft(3).shiftRight(3 - (int) (e & 3));
    BigInteger rest3 = hx.shiftLeft(fb).and(m131);
    long r = 0;
    if (z) {
      if (ieee) r = dbl ? zs << 63 : zs << 31;
      else if (fmt == 3 && zeOk && m8 != 0) r = ze << fb;
    } else if (fmt == 3) {
      kept = hx.shiftRight(67).longValue() >>> (64 - fb);
      g = bit(rest3, 130);
      st = rest3.and(mask(130)).signum() != 0 ? 1 : 0;
      mr = kept + up(rm, (int) s, (int) (kept & 1), g, st);
      carry = bit(mr, fb & 63);
      mant = carry != 0 ? 1L << (fb - 4) : mr;
      long be = sx14(k + carry + 64);
      fx = (g | st) != 0;
      if (be > 127) {
        fv = true;
        if (m4 != 0) { fx = true; r = largest; }
        else r = sbit | (be & 127) << fb | mant;
      } else if (be < 0) {
        fu = true;
        if (m9 != 0) r = sbit | (be & 127) << fb | mant;
        else fx = true;
      } else r = sbit | (be & 127) << fb | mant;
    } else if (xr > emax) {
      fv = true;
      if (trap) {
        fx = inex;
        long ef = sx14(xr - wrapb + bias);
        r = sbit | (ef & 0x3FFF & emask) << fb | mant & fmask;
      } else {
        fx = true;
        if (m4 != 0 || ieee && (rm == 3 || rm == 1 && s == 0 || rm == 2 && s != 0)) r = largest;
        else if (ieee) r = sbit | emask << fb;
        else {
          fr = true;
          r = dbl ? 1L << 63 : 1L << 31;
        }
      }
    } else if (xr < emin) {
      if (!ieee) { fu = true; fx = true; }
      else if (trap) {
        fu = true;
        fx = inex;
        long ef = sx14(xr + wrapb + bias);
        r = sbit | (ef & 0x3FFF & emask) << fb | mant & fmask;
      } else if (m7 != 0) { fu = true; fx = true; r = sbit; }
      else { fx = inex2; fu = inex2; r = sbit | rd; }
    } else {
      fx = inex;
      long ef = sx14(xr + bias);
      r = sbit | (ef & 0x3FFF & emask) << fb | mant & fmask;
    }
    return new long[] {r, fx ? 1 : 0, fu ? 1 : 0, fv ? 1 : 0, fr ? 1 : 0};
  }

  // ---------------------------------------------------------------- result
  /** {Y, fl}. */
  static long[] result(long[] c, long[] pr, int fmt) {
    boolean spec = c[SPEC] != 0, dbl = c[PDBL] != 0, isint = c[INT] != 0;
    int op = (int) c[OP], rfmt = (int) c[RFMT];
    long r = spec ? c[SW] : pr[0];
    long x = c[FX] | (spec ? 0 : pr[1]), u = spec ? 0 : pr[2];
    long v = c[FV] | (spec ? 0 : pr[3]), rr = c[FR] | (spec ? 0 : pr[4]);
    if (!isint && (op == 4 || op == 5)) { x = c[FX]; u = 0; v = c[FV]; rr = c[FR]; }
    int s0 = dbl ? bit(r, 63) : bit(r, 31);
    long ns;
    int sq = (int) c[CSQ], sf = (int) c[CSF];
    if ((op == 0 || op == 4 || op == 5) && (sq & 2) != 0) ns = (sq & 1) != 0 ? c[SGNT] : c[SGNP];
    else ns = sf == 0 ? s0 : sf == 1 ? s0 ^ 1 : sf & 1;
    boolean zero, resv;
    long e8 = dbl ? r >>> 55 & 0xFF : r >>> 23 & 0xFF, e11 = dbl ? r >>> 52 & 0x7FF : r >>> 23 & 0xFF;
    switch (rfmt) {
      case 0 -> { zero = dbl ? (r & Long.MAX_VALUE) == 0 : (r & 0x7FFFFFFFL) == 0; resv = false; }
      case 1 -> { zero = e8 == 0 && s0 == 0; resv = e8 == 0 && s0 != 0; }
      case 2 -> { zero = e11 == 0 && s0 == 0; resv = e11 == 0 && s0 != 0; }
      default -> { zero = dbl ? (r & ((1L << 56) - 1)) == 0 : (r & 0xFFFFFF) == 0; resv = false; }
    }
    if (!isint && !resv && !(rfmt != 0 && zero)) {
      if (dbl) r = r & Long.MAX_VALUE | ns << 63;
      else r = r & ~(1L << 31) | ns << 31;
    }
    int s1 = dbl ? bit(r, 63) : bit(r, 31);
    zero = switch (rfmt) {
      case 0 -> dbl ? (r & Long.MAX_VALUE) == 0 : (r & 0x7FFFFFFFL) == 0;
      case 1 -> e8 == 0 && s1 == 0;
      case 2 -> e11 == 0 && s1 == 0;
      default -> dbl ? (r & ((1L << 56) - 1)) == 0 : (r & 0xFFFFFF) == 0;
    };
    int key = fmt << 4 | op & 15, row;
    row = switch (key) {
      case 0x00, 0x01, 0x02, 0x0B, 0x0C -> 0b11111;
      case 0x08, 0x0A -> 0b01111;
      case 0x09 -> 0b10111;
      case 0x10 -> 0b10110;
      case 0x20, 0x11, 0x12, 0x21, 0x22 -> 0b11110;
      case 0x18, 0x28 -> 0b01110;
      case 0x19, 0x29 -> 0b10110;
      case 0x1A, 0x2A -> 0b01111;
      case 0x1B, 0x2B, 0x1C, 0x2C, 0x3C -> 0b11111;
      case 0x30, 0x39 -> 0b10100;
      case 0x31, 0x32 -> 0b11100;
      case 0x38 -> 0b01100;
      case 0x3A -> 0b00101;
      case 0x3B -> 0b11110;
      default -> 0;
    };
    long y, fl = 0;
    long z = zero ? 1 : 0;
    if (c[FIN] != 0) {
      y = c[FW];
      fl = c[FFL];
    } else {
      y = dbl ? r : r << 32 | r & 0xFFFFFFFFL;
      fl = (long) s1 << 6;
      if (isint) {
        fl |= z << 5 | x << 4;
        if (op == 7) fl |= u << 3 | v << 2 | rr << 1;
      } else if (op == 3) {
        fl |= (c[CMP] >> 1) << 3;
        if (fmt != 3) fl |= (c[CMP] & 1) << 2 | rr << 1;
        if (fmt == 0) fl |= c[FI];
      } else if (op == 4 || op == 5) {
        fl |= z << 5 | c[W] << 3;
        if (fmt != 3) fl |= rr << 1;
        if (fmt == 0) fl |= c[FI];
      } else {
        fl |= z << 5 | row & (x << 4 | u << 3 | v << 2 | rr << 1 | c[FI]);
      }
    }
    return new long[] {y, fl};
  }

  // ---------------------------------------------------------------- the chip
  static final long[][] KONST = {
      {0x3FE0000000000000L, 0x3FF0000000000000L, 0x4000000000000000L, 0x4008000000000000L,
       0x400921FB54442D18L},
      {0x4000000000000000L, 0x4080000000000000L, 0x4100000000000000L, 0x4140000000000000L,
       0x41490FDAA22168C2L},
      {0x4000000000000000L, 0x4010000000000000L, 0x4020000000000000L, 0x4028000000000000L,
       0x402921FB54442D18L},
      {0x4080000000000000L, 0x4110000000000000L, 0x4120000000000000L, 0x4130000000000000L,
       0x413243F6A8885A31L}};

  /** Operand mux: {w, dbl}. */
  static long[] operand(int sel, boolean isint, int fmt, ChipState st) {
    long[] r = st.r;
    if ((sel & 8) != 0) return new long[] {st.m[0][sel & 7], st.m[1][sel & 7]};
    if (sel == 0) return new long[] {r[RQ], r[RDBL]};
    if (sel == 1) return new long[] {r[SQ], r[SDBL]};
    int s3 = sel & 7;
    long k;
    if (!isint && s3 >= 3) k = KONST[fmt][s3 - 3];
    else k = switch (s3) {
      case 3 -> isint ? -1L : 0;
      case 4 -> 1;
      case 5 -> 2;
      case 6 -> 3;
      case 7 -> 0x8000000000000000L;
      default -> 0;
    };
    return new long[] {k, 1};
  }

  static long wv(long v, boolean dbl) {
    return dbl ? v : (long) (int) (v >>> 32);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState st) {
    long[] r = st.r;
    long R = in[1], S = in[2];
    boolean edge = rise(in, prev, 0);
    for (int pass = 0; pass < 2; pass++) {
      int mode = (int) r[MODE];
      int fmt = mode & 3, alt = mode >> 2 & 3;
      int m4 = mode >> 4 & 1, m5 = mode >> 5 & 1, m6 = mode >> 6 & 1, m7 = mode >> 7 & 1;
      int m8 = mode >> 8 & 1, m9 = mode >> 9 & 1, m11 = mode >> 11 & 1, m12 = mode >> 12 & 1;
      int m13 = mode >> 13 & 1, m14 = mode >> 14 & 1, m15 = mode >> 15 & 1, m16 = mode >> 16 & 1;
      int m17 = mode >> 17 & 1, m18 = mode >> 18 & 1, m19 = mode >> 19 & 1, m20 = mode >> 20 & 1;
      int ins = (int) r[IR], rm = (int) r[RM], sdf = (int) r[SDF], tsel = (int) r[TSEL];
      // ALU: first stage
      boolean abOn = r[ABV] != 0 && m20 != 0;
      long abIns = r[ABINS];
      int eI = abOn ? (int) (abIns >> 8) : ins, eRM = abOn ? (int) (abIns >> 5 & 7) : rm;
      int eSDF = abOn ? (int) (abIns >> 4 & 1) : sdf, tselE = abOn ? (int) (abIns & 15) : tsel;
      boolean tintE = (eI & 32) != 0;
      long[] po = operand((int) r[PSEL], (ins & 32) != 0, fmt, st);
      long[] qo = operand((int) r[QSEL], (ins & 32) != 0, fmt, st);
      long[] to = operand(tselE, tintE, fmt, st);
      long P = po[0], Q = qo[0], T = to[0];
      boolean pdbl = po[1] != 0, qdbl = qo[1] != 0, tdbl = to[1] != 0;
      long[] lp = unpack(P, pdbl, fmt), lq = unpack(Q, qdbl, fmt);
      long pv = wv(P, pdbl), qv = wv(Q, qdbl), tv = wv(T, tdbl);
      boolean idbl = sdf == 0;
      int pneg = m11 & (idbl ? bit(pv, 63) : bit(pv, 31));
      int qneg = m11 & (idbl ? bit(qv, 63) : bit(qv, 31));
      long pmag = idbl ? (pneg != 0 ? -pv : pv) : (pneg != 0 ? -pv : pv) & 0xFFFFFFFFL;
      long qmag = idbl ? (qneg != 0 ? -qv : qv) : (qneg != 0 ? -qv : qv) & 0xFFFFFFFFL;
      boolean i5 = (ins & 32) != 0;
      BigInteger lprod = u(i5 ? pmag : lp[M]).multiply(u(i5 ? qmag : lq[M]));
      long[] pu = abOn ? java.util.Arrays.copyOfRange(r, ABP, ABP + 10) : lp;
      long[] qu = abOn ? java.util.Arrays.copyOfRange(r, ABQ, ABQ + 10) : lq;
      BigInteger prod = abOn ? of(r[ABPH], r[ABPL]) : lprod.and(mask(112));
      int tfmt = !tintE && (eI & 31) == 12 ? alt : fmt;
      long[] tu = unpack(T, tdbl, tfmt);
      long[] iu = intUnit(ins, rm, idbl, m11, m12, m13, pv, qv, tv, lprod, pneg ^ qneg);
      long[] path = operation(eI, eRM, eSDF, fmt, alt, m4, m5, pu, qu, tu, prod, iu[0], iu[1]);
      // ALU: second stage
      long[] c = m20 == 0 || m19 == 0 && abOn ? path
          : java.util.Arrays.copyOfRange(r, BC, BC + NPATH);
      long[] pr = renormalize(c[VS], c[VE], of(c[VFH], c[VFL]), c[VZ] != 0, c[VZS], c[VZE],
                              c[VZEOK] != 0, (int) c[RFMT], c[PDBL] != 0, (int) c[PRM], m4, m6,
                              m7, m8, m9);
      long[] res = result(c, pr, fmt);
      long y = res[0], yfl = res[1];
      int ySdf = c[PDBL] != 0 ? 0 : 1;
      if (pass == 0 && edge) {
        // operand router (rising-edge half) and the operand registers
        long rt = m15 != 0 ? r[RTP] : r[RTN], stt = m15 != 0 ? r[STP] : r[STN];
        long rd, sd;
        if (m16 != 0) {
          rd = m14 != 0 ? R << 32 | S : rt << 32 | stt;
          sd = m14 != 0 ? rt << 32 | stt : R << 32 | S;
        } else if (m14 == 0) {
          rd = R << 32 | rt;
          sd = S << 32 | stt;
        } else {
          rd = rt << 32 | R;
          sd = stt << 32 | S;
        }
        if (m15 != 0) {
          r[RTP] = R;
          r[STP] = S;
        }
        if (in[5] == 0) { r[RQ] = rd; r[RDBL] = in[3] ^ 1; }
        if (in[6] == 0) { r[SQ] = sd; r[SDBL] = in[4] ^ 1; }
        if (in[9] == 0) {
          r[PSEL] = in[10]; r[QSEL] = in[11]; r[TSEL] = in[12];
          r[RM] = in[13]; r[IR] = in[14]; r[SDF] = in[15];
        }
        if ((ins & 31) == 31) r[MODE] = R & 0x1FFFFF;
        if (in[8] == 0) {
          st.m[0][(int) in[16]] = y;
          st.m[1][(int) in[16]] = ySdf ^ 1;
        }
        if (in[7] == 0) r[FREG] = y;
        r[STAT] = yfl;
        r[ABV] = m20 != 0 && (ins & 63) == 8 ? 1 : 0;
        r[ABINS] = (long) ins << 8 | rm << 5 | sdf << 4 | tsel;
        System.arraycopy(lp, 0, r, ABP, 10);
        System.arraycopy(lq, 0, r, ABQ, 10);
        r[ABPH] = hi(lprod) & 0xFFFFFFFFFFFFL;
        r[ABPL] = lprod.longValue();
        System.arraycopy(path, 0, r, BC, NPATH);
        continue;
      }
      if (pass == 0 && fall(in, prev, 0) && m15 == 0) {
        r[RTN] = R;
        r[STN] = S;
      }
      long f = m17 != 0 ? y : r[FREG];
      long fOut = in[17] != 0 ? f >>> 32 : f & 0xFFFFFFFFL;
      long flOut = m18 != 0 ? yfl : r[STAT];
      boolean oef = in[18] == 0, oes = in[19] == 0, slave = in[20] != 0;
      out[0] = fOut;
      out[1] = oef && slave ? 1 : 0;
      out[2] = flOut;
      out[3] = oes && slave ? 1 : 0;
      out[4] = oef && in[21] != fOut || oes && in[22] != flOut ? 1 : 0;
      return;
    }
  }
}
