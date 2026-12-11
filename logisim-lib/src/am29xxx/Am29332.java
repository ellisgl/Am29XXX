package am29xxx;

/** Am29332 32-bit extended function ALU (rtl/am29332*.v). */
public class Am29332 extends Chip {
  public Am29332() {
    super("Am29332", "CP I:9 DA:32 DB:32 PA:4 PB:4 P:6 W:5 BOROW MCIN MLINK MM RS HOLD OEY_n SLAVE"
        + " Y_in:32 PY_in:4 FLAGS_in:5 PERR_in | Y_out:32 Y_oe PY_out:4 FLAGS_out:5 FLAGS_oe"
        + " PERR_out PERR_oe MSERR");
  }

  static final long M32 = 0xFFFFFFFFL, M34 = (1L << 34) - 1;
  static final int ST = 0, Q = 1;

  @Override
  protected ChipState newState() {
    return new ChipState(2);
  }

  static int bit(long v, int i) {
    return (int) (v >>> i & 1);
  }

  static long par4(long y) {
    long p = 0;
    for (int i = 0; i < 4; i++) p |= (long) (Long.bitCount(y >>> 8 * i & 0xFF) & 1) << i;
    return p;
  }

  /** The ALU outputs (am29332_alu.v). */
  static final class Alu {
    final long bm;
    final int msb;
    long r, zsel, ncv, sum;
    int ym, yf, us, qm, qf, fe, fc, fv, fl, fmf, fs, zv, nm, nv, prv, stb, cout, cmsb;
    boolean yfull, zm, nce, pre, ldst;

    void addw(long a, long b, long c) {
      sum = (a & bm) + (b & bm) + c;
      cout = bit(sum, msb + 1);
      cmsb = bit(a, msb) ^ bit(b, msb) ^ bit(sum, msb);
    }

    static long ncarry(long a, long b, int c) {
      long v = 0;
      int dp = 0;
      for (int i = 0; i < 8; i++) {
        int ab = (int) ((a >>> 4 * i & 15) + (b >>> 4 * i & 15)), t = ab + c;
        int d = t > 9 || ab == 9 && dp != 0 && c == 0 ? 1 : 0;
        v |= (long) d << i;
        dp = d;
        c = t >> 4 & 1;
      }
      return v;
    }

    static long nborrow(long a, long b, int c) {
      long v = 0;
      for (int i = 0; i < 8; i++) {
        int t = (int) ((a >>> 4 * i & 15) + (b >>> 4 * i & 15)) + c;
        c = t >> 4 & 1;
        v |= (long) (c ^ 1) << i;
      }
      return v;
    }

    long sx34(long v) {
      long x = v & bm;
      if (bit(v, msb) != 0) x |= ~bm & M34;
      return x;
    }

    Alu(int op, int bwc, long bm, int msb, long a, long b, long q, long str, int cin, int lin,
        int borow, int pos, long fun, long fm, long fm0) {
      this.bm = bm;
      this.msb = msb;
      zsel = bm;
      int nflag = bit(str, 17), zflag = bit(str, 19), mflag = bit(str, 21), sflag = bit(str, 22);
      long ncr = str >>> 24 & 0xFF;
      int msn = (bwc << 1) - 1 & 7;
      long fsel = (pos & 32) != 0 ? fm0 : fm;
      long ab = (op & 1) != 0 ? b : a;
      final int C = 1, N = 2, V = 4, Z = 8, L = 16, MF = 32, S = 64;
      switch (op) {
        case 0x00, 0x01 -> { r = ab; us = 4; fe = Z | N; }
        case 0x02, 0x03 -> { r = ab; us = 5; fe = Z | N; zsel = M32; nm = 1; }
        case 0x04 -> r = str;
        case 0x05 -> r = q;
        case 0x06, 0x07 -> { r = ab; us = 2; qm = 1; fe = Z | N; }
        case 0x0E -> { r = a; us = 0; fe = Z | N; }
        case 0x0F -> { r = b; us = 1; fe = Z | N; }
        case 0x1C, 0x1D -> { r = ab; us = 3; ldst = true; if (bwc == 0 || bwc == 3) fe = 31; }
        case 0x08 -> { r = ~a & M32; us = 1; fe = Z | N; }
        case 0x09 -> { r = ~b & M32; us = 0; fe = Z | N; }
        case 0x3C -> { r = 0; fe = Z | N; zm = true; zv = 1; nm = 2; nv = 0; }
        case 0x3D -> { r = nflag != 0 ? M34 : 0; fe = Z; zm = true; zv = nflag ^ 1; }
        case 0x3E -> { r = a | b; fe = Z | N; }
        case 0x3F -> { r = a ^ b; fe = Z | N; }
        case 0x40 -> { r = a & b; fe = Z | N; }
        case 0x41 -> { r = ~(a ^ b) & M32; fe = Z | N; }
        case 0x0C, 0x0D -> {
          long x = ab & bm;
          int prio = 0;
          if (x != 0 && bit(x, msb) == 0)
            for (int k = 0; k < 32; k++) if (bit(x, k) != 0 && k < msb) prio = msb - k & 31;
          r = prio; us = 4; fe = Z; zm = true; zv = x == 0 ? 1 : 0; pre = true; prv = prio;
        }
        case 0x0A, 0x0B, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x1B,
            0x42, 0x43, 0x44, 0x45, 0x46, 0x47 -> {
          long aa, bb;
          int ci;
          boolean sub = false;
          if (op == 0x0A || op == 0x0B) {
            aa = 0; bb = ~ab & M32; ci = 1; sub = true; us = (op & 1) != 0 ? 0 : 1;
          } else if (op <= 0x1B) {
            long corr = (op >> 2 & 3) == 0 ? 1 : (op >> 2 & 3) == 1 ? 2 : 4;
            aa = ab;
            if ((op & 2) != 0) { bb = corr; ci = 0; }
            else { bb = ~corr & M32; ci = 1; sub = true; }
            us = (op & 1) != 0 ? 0 : 1;
          } else {
            switch (op) {
              case 0x42 -> { aa = a; bb = b; ci = 0; }
              case 0x43 -> { aa = a; bb = b; ci = cin; }
              case 0x44 -> { aa = a; bb = ~b & M32; ci = 1; sub = true; }
              case 0x45 -> { aa = a; bb = ~b & M32; ci = cin ^ borow; sub = true; }
              case 0x46 -> { aa = b; bb = ~a & M32; ci = 1; sub = true; }
              default -> { aa = b; bb = ~a & M32; ci = cin ^ borow; sub = true; }
            }
          }
          addw(aa, bb, ci);
          r = sum;
          fe = C | V | Z | N;
          fc = op == 0x42 || op == 0x43 ? cout : cout ^ borow;
          fv = cmsb ^ cout;
          nce = true;
          ncv = sub ? nborrow(aa, bb, ci) : ncarry(aa, bb, ci);
        }
        case 0x48, 0x49, 0x4A, 0x4B -> {
          long corr = 0;
          for (int k = 0; k < 8; k++) if (bit(ncr, k) != 0) corr |= 6L << 4 * k;
          if ((op & 2) == 0) { addw(ab, corr, 0); fc = bit(ncr, msn); }
          else { addw(ab, ~corr & M32, 1); fc = bit(ncr, msn) ^ borow ^ 1; }
          r = sum;
          us = (op & 1) != 0 ? 0 : 1;
          fe = C | V | Z | N;
          fv = bit(ncr, msn) ^ bit(ncr, msn - 1 & 7);
        }
        case 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x2D,
            0x2E, 0x2F -> {
          r = ab; ym = 1; us = (op & 1) != 0 ? 0 : 1;
          int sel = op >> 2 & 3;
          yf = switch (sel) {
            case 0 -> 0;
            case 1 -> 1;
            case 2 -> lin;
            default -> nflag;
          };
          fe = Z | N | L;
          if (sel == 0) { nm = 2; nv = 0; }
          if (sel == 1) { nm = 2; nv = 1; }
          if ((op & 2) != 0) { qm = 2; qf = bit(ab, 0); fl = bit(q, 0); }
          else fl = bit(ab, 0);
        }
        case 0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39, 0x3A, 0x3B -> {
          r = ab; ym = 2; us = (op & 1) != 0 ? 0 : 1;
          int sel = op >> 2 & 3;
          int fsgn = sel == 0 ? 0 : sel == 1 ? 1 : lin;
          if ((op & 2) != 0) { yf = bit(q, msb); qm = 3; qf = fsgn; }
          else yf = fsgn;
          fe = Z | N | L | V;
          fl = bit(ab, msb);
          fv = bit(ab, msb) ^ bit(ab, msb - 1);
        }
        case 0x5B, 0x5C, 0x5E, 0x5F -> {
          long as = op == 0x5E || op == 0x5F ? sx34(a) : a & bm, fsum;
          if (op == 0x5B || op == 0x5F) {
            fsum = switch ((int) (q & 3)) {
              case 0 -> 0;
              case 1 -> as;
              case 2 -> -(as << 1) & M34;
              default -> -as & M34;
            };
          } else {
            long bs = sx34(b);
            int boothsel = (int) (q & 3) << 1 | mflag;
            fsum = switch (boothsel) {
              case 1, 2 -> bs + as;
              case 5, 6 -> bs - as;
              case 3 -> bs + (as << 1);
              case 4 -> bs - (as << 1);
              default -> bs;
            } & M34;
          }
          r = fsum; ym = 3; us = 0; qm = 4; qf = (int) (fsum & 3); fe = MF; fmf = bit(q, 1);
        }
        case 0x5D -> {
          if (mflag != 0) { addw(a, b, 0); r = sum; } else r = b;
          fe = Z;
        }
        case 0x4E, 0x4F -> {
          r = b; ym = 2; yf = bit(q, msb);
          fe = Z | N | L | MF | S;
          fl = bit(b, msb);
          qm = 3;
          if (op == 0x4E) {
            int qb = bit(a, msb) ^ bit(b, msb) ^ 1;
            qf = qb; fmf = qb; fs = bit(b, msb);
          } else { qf = 0; fmf = 1; fs = 0; }
        }
        case 0x50, 0x51, 0x54, 0x55, 0x53, 0x57 -> {
          addw(b, mflag != 0 ? ~a & M32 : a, op == 0x53 || op == 0x57 ? cin : mflag);
          int fsgn = bit(sum, msb), esgn = sflag ^ mflag ^ cout;
          fe = C | Z; fc = cout;
          r = sum;
          switch (op) {
            case 0x50 -> {
              int qb = bit(a, msb) ^ fsgn ^ 1;
              ym = 2; yf = bit(q, msb); qm = 3; qf = qb;
              fe |= MF | L | N; fmf = qb; fl = fsgn;
            }
            case 0x51 -> { qm = 3; qf = 1; fe |= MF | N; fmf = fsgn ^ bit(a, msb) ^ 1; }
            case 0x54 -> {
              int qb = esgn ^ 1;
              ym = 2; yf = bit(q, msb); qm = 3; qf = qb;
              fe |= MF | L | S; fmf = qb; fl = fsgn; fs = fsgn;
            }
            case 0x55 -> {
              int qb = esgn ^ 1;
              qm = 3; qf = qb;
              fe |= MF | S | N; fmf = qb; fs = 0; nm = 2; nv = esgn;
            }
            case 0x53 -> {
              int qb = bit(a, msb) ^ fsgn ^ 1;
              ym = 2; yf = lin; qm = 5; qf = qb;
              fe |= MF | L; fmf = qb; fl = fsgn;
            }
            default -> {
              int qb = esgn ^ 1;
              ym = 2; yf = lin; qm = 5; qf = qb;
              fe |= MF | L | S; fmf = qb; fl = fsgn; fs = fsgn;
            }
          }
        }
        case 0x52, 0x56 -> {
          sum = b + (mflag != 0 ? ~a & M32 : a) + (op == 0x56 ? cin : mflag);
          r = sum; ym = 2; yfull = true; us = 6;
          yf = op == 0x52 ? bit(q, msb) : lin;
          if (op == 0x52) { qm = 3; qf = 0; }
          fe = C | L | Z; fc = bit(sum, 32); fl = bit(sum, 31);
          zsel = M32;
        }
        case 0x5A -> {
          if ((bit(q, msb) ^ sflag) != 0) addw(b, ~a & M32, 1);
          else addw(b, a, 0);
          r = sum;
          fe = Z; zm = true; zv = sflag != 0 && (sum & M32 & bm) == 0 ? 1 : 0;
        }
        case 0x58 -> {
          if ((zflag ^ nflag ^ sflag) != 0) {
            if (mflag == 0) addw(b, a, 0); else addw(b, ~a & M32, 1);
          } else addw(b, 0, 0);
          r = sum; fe = C; fc = cout;
        }
        case 0x59 -> {
          if ((zflag ^ nflag ^ sflag) != 0) {
            if (mflag == 0) addw(b, M32, 0); else addw(b, 1, 0);
          } else addw(b, 0, 0);
          r = sum; fe = C | V; fc = cout; fv = cmsb ^ cout;
        }
        case 0x60, 0x61, 0x62, 0x63, 0x64, 0x65 -> {
          r = fun; us = 6; fe = Z | N; zsel = M32; nm = 1;
        }
        case 0x66, 0x67, 0x7E -> {
          long x = op == 0x66 ? a : op == 0x67 ? b : str;
          r = bit(x, pos & 31) ^ (pos >> 5); us = 6;
          fe = Z | L; zsel = M32; fl = (int) r;
        }
        case 0x68, 0x69, 0x6A, 0x6B -> {
          long mask = 1L << (pos & 31);
          r = (op & 2) != 0 ? ab & ~mask : ab | mask; us = 6;
          fe = Z | N; zm = true; zv = op >> 1 & 1; nm = 1;
        }
        case 0x6C, 0x6D -> { stb = (op & 1) != 0 ? 2 : 1; us = 6; }
        case 0x6E, 0x6F, 0x71, 0x73, 0x75, 0x77, 0x79 -> {
          long x = switch (op) {
            case 0x6E -> ~b & M32;
            case 0x6F -> b;
            case 0x71 -> ~a & M32;
            case 0x73 -> a;
            case 0x75 -> a | b;
            case 0x77 -> a ^ b;
            default -> a & b;
          };
          r = x & fm | b & ~fm & M32; us = 6;
          fe = Z | N; zsel = fm; nm = 1;
        }
        case 0x70, 0x72, 0x74, 0x76, 0x78, 0x7A, 0x7B -> {
          long x = switch (op) {
            case 0x70 -> ~fun & M32;
            case 0x74 -> fun | b;
            case 0x76 -> fun ^ b;
            case 0x78 -> fun & b;
            default -> fun;
          };
          long mask = op == 0x7A || op == 0x7B ? 0 : b;
          r = x & fsel | mask & ~fsel & M32; us = 6;
          fe = Z | N; zsel = fsel; nm = 1;
        }
        case 0x7C, 0x7D -> { r = fun & fm0; us = 6; fe = Z | N; zsel = M32; nm = 1; }
        case 0x7F -> { r = (pos & 32) != 0 ? ~fm & M32 : fm; us = 6; }
        default -> r = b;
      }
    }
  }

  static long view(long s, int bor) {
    int b13 = (bor != 0 ? bit(s, 16) : bit(s, 16) ^ 1) | bit(s, 19);
    int b14 = bit(s, 17) ^ bit(s, 18);
    return s & 0xFF7F1FFFL | (long) (b14 | bit(s, 19)) << 15 | (long) b14 << 14 | (long) b13 << 13;
  }

  static long funnel(int op, long a, long b, int pos) {
    boolean neg = (pos & 32) != 0;
    boolean useB = op == 0x61 || op == 0x63 || op == 0x65 || op == 0x7B;
    long x = useB ? b : a;
    boolean signFill = (op == 0x60 || op == 0x61) && bit(x, 31) != 0;
    long hi, lo;
    int n = pos & 31;
    if (op == 0x64 || op == 0x65) { hi = x; lo = x; }
    else if (op == 0x7C || op == 0x7D) {
      boolean c = op == 0x7C;
      if (!neg) { hi = c ? b : a; lo = c ? a : b; }
      else { hi = c ? a : b; lo = c ? b : a; }
    } else if (op >= 0x60 && op <= 0x63) {
      if (!neg) { hi = x; lo = 0; } else { hi = signFill ? M32 : 0; lo = x; }
    } else {
      if (!neg) { hi = x; lo = 0; } else { hi = x; lo = x; }
    }
    return (hi << 32 | lo) << n >>> 32;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    int i = (int) in[1], op = i & 0x7F, bwc = i >> 7;
    int msb = ((bwc - 1) & 3) << 3 | 7;
    long bm = switch (bwc) {
      case 1 -> 0xFFL;
      case 2 -> 0xFFFFL;
      case 3 -> 0xFFFFFFL;
      default -> M32;
    };
    long a = in[2], b = in[3];
    int borow = (int) in[8];
    boolean hold = in[13] != 0;
    long perr = par4(a) != in[4] || par4(b) != in[5] ? 1 : 0;
    long st = s.r[ST], q = s.r[Q], str = view(st, borow);
    int cin = in[11] != 0 ? (int) in[9] : bit(st, 16), lin = in[11] != 0 ? (int) in[10] : bit(st, 20);
    int width = (int) ((bwc & 1) != 0 ? st >>> 8 & 31 : in[7]);
    int pos = (int) ((bwc & 2) != 0 ? st & 63 : in[6]);
    long ones = width == 0 ? M32 : (1L << width) - 1, fm0 = ones, fm = ones << (pos & 31) & M32;
    long fun = funnel(op, a, b, pos);
    Alu al = new Alu(op, bwc, bm, msb, a, b, q, str, cin, lin, borow, pos, fun, fm, fm0);
    long r = al.r;
    // up/down shifter
    long sh = switch (al.ym) {
      case 1 -> (r & M32 & bm) >>> 1 | (long) al.yf << msb;
      case 2 -> al.yfull ? (r << 1 | al.yf) & M32 : (r << 1 | al.yf) & bm;
      case 3 -> r >>> 2 & bm;
      default -> r & M32;
    };
    long un = switch (al.us) {
      case 0 -> b;
      case 1 -> a;
      case 2 -> q;
      case 3 -> str;
      case 5 -> bit(sh, msb) != 0 ? M32 : 0;
      default -> 0;
    };
    long ySh = al.us == 6 ? sh : sh & bm | un & ~bm & M32;
    // next status
    int zf = al.zm ? al.zv : (ySh & al.zsel) == 0 ? 1 : 0;
    int nf = al.nm == 0 ? bit(ySh, msb) : al.nm == 1 ? bit(ySh, 31) : al.nv;
    long sn;
    if (al.ldst) sn = r & bm | st & ~bm & M32;
    else {
      sn = st;
      if (al.pre) sn = sn & ~0xFFL | al.prv;
      if (al.stb == 1) sn |= 1L << (pos & 31);
      if (al.stb == 2) sn &= ~(1L << (pos & 31));
      int[] fv = {al.fc, nf, al.fv, zf, al.fl, al.fmf, al.fs};
      for (int k = 0; k < 7; k++) if ((al.fe >> k & 1) != 0) sn = sn & ~(1L << 16 + k) | (long) fv[k] << 16 + k;
      if (al.nce) sn = sn & 0xFFFFFFL | al.ncv << 24;
    }
    sn &= ~0x0080E000L & M32;
    long y = al.stb != 0 ? view(sn, borow) : ySh;
    // Q shifter
    long qs = switch (al.qm) {
      case 1 -> r & M32;
      case 2 -> (q & bm) >>> 1 | (long) (al.qf & 1) << msb;
      case 3 -> (q << 1 | al.qf & 1) & M32;
      case 4 -> (q & bm) >>> 2 | (long) al.qf << (msb - 1);
      default -> q;
    };
    long qn = al.qm == 5 ? q & ~1L | al.qf & 1 : (qs & bm | q & ~bm) & M32;
    // flags
    long regF = bit(st, 20) << 4 | bit(st, 18) << 3 | bit(st, 17) << 2 | bit(st, 19) << 1 | bit(st, 16);
    long aluF = bit(sn, 20) << 4 | bit(sn, 18) << 3 | bit(sn, 17) << 2 | bit(sn, 19) << 1 | bit(sn, 16);
    int fe = al.fe;
    long aff = (fe >> 4 & 1) << 4 | (fe >> 2 & 1) << 3 | (fe >> 1 & 1) << 2 | (fe >> 3 & 1) << 1 | fe & 1;
    boolean live = in[12] == 0 && !hold;
    long flags = live ? aluF & aff | regF & ~aff & 31 : regF;
    long py = par4(y);
    boolean oey = in[14] == 0, slave = in[15] != 0;
    boolean mserr = oey && (y != in[16] || py != in[17]) || flags != in[18] || perr != in[19];
    if (rise(in, prev, 0) && !hold) {
      s.r[ST] = sn;
      s.r[Q] = qn;
      // outputs are re-evaluated from the new state
      long[] o2 = new long[out.length];
      eval(in, in, o2, s);
      System.arraycopy(o2, 0, out, 0, out.length);
      return;
    }
    long[] o = {y, oey && !slave ? 1 : 0, py, flags, slave ? 0 : 1, perr, slave ? 0 : 1,
                mserr ? 1 : 0};
    System.arraycopy(o, 0, out, 0, o.length);
  }
}
