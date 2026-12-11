package am29xxx;

/** Am2903 four-bit superslice (rtl/am2903*.v). */
public class Am2903 extends Chip {
  static final String INS = "CP I:9 IEN_n A:4 B:4 WE_n EA %s:4 OEB_n DB_in:4 CN OEY_n Y_in:4"
      + " Z_in LSS_n WRITE_MSS_in SIO0_in SIO3_in QIO0_in QIO3_in | DB_out:4 DB_oe Y_out:4 Y_oe%s"
      + " CN4 G_n_N P_n_OVR Z_out WRITE_MSS_out WRITE_MSS_oe"
      + " SIO0_out SIO0_oe SIO3_out SIO3_oe QIO0_out QIO0_oe QIO3_out QIO3_oe";

  /** The Am29203 (BCD and multiprecision special functions, DA bus output). */
  final boolean v203;

  public Am2903() {
    super("Am2903", String.format(INS, "DA", ""));
    v203 = false;
  }

  protected Am2903(String name) {
    super(name, String.format(INS, "DA_in", " DA_out:4 DA_oe"));
    v203 = true;
  }

  @Override
  protected ChipState newState() {
    return new ChipState(2, 16);         // Q, sign-compare flip-flop; RAM
  }

  static int b(int v, int i) {
    return v >> i & 1;
  }

  static int par(int v) {
    return Integer.bitCount(v) & 1;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState st) {
    long[] ram = st.m[0];
    int ins = (int) in[1], i0 = ins & 1, fn = ins >> 1 & 15, dst = ins >> 5 & 15;
    int ienN = (int) in[2], z = (int) in[13], cn = (int) in[10];
    int sio0 = (int) in[16], sio3 = (int) in[17];
    boolean mp = v203 && (ins & 31) == 0b10000 && (dst == 1 || dst == 9);
    boolean special = (ins & 31) == 0 || mp;
    boolean spOk = v203 ? special : special && ((dst & 1) == 0 || dst == 5);
    int lss = (int) in[14] ^ 1;
    boolean mss = in[14] != 0 && in[15] == 0;
    int qop;                             // 0 hold, 1 down, 2 up, 3 load
    boolean writeN;
    if (special) {
      qop = switch (dst) {
        case 0, 2, 6 -> 1;
        case 8, 0xE, 0xA, 0xC -> 2;
        case 1 -> v203 && !mp ? 1 : 0;
        case 9 -> v203 && !mp ? 2 : 0;
        default -> 0;
      };
      writeN = !v203 && !spOk;
    } else {
      qop = switch (dst) {
        case 2, 3, 5 -> 1;
        case 6, 7 -> 3;
        case 0xA, 0xB, 0xD -> 2;
        default -> 0;
      };
      writeN = dst == 5 || dst == 6 || dst == 0xC || dst == 0xD;
    }
    boolean yOe = in[11] == 0, dbOe = in[8] == 0;
    for (int k = 0; k < 2; k++) {
      int ramA = (int) ram[(int) in[3]], ramB = (int) ram[(int) in[4]], q = (int) st.r[0];
      int sc = (int) st.r[1];
      int r = in[6] != 0 ? (int) in[7] : ramA;
      int s = i0 != 0 ? q : dbOe ? ramB : (int) in[9];
      // ALU
      int ra = 0, sa = s, gl = 0, pl = 15, fl = 0;
      boolean logic = false;
      if (special) {
        switch (dst) {
          case 0, 2 -> ra = z != 0 ? r : 0;
          case 6 -> ra = z != 0 ? ~r & 15 : 0;
          case 4 -> ra = lss;
          case 5 -> sa = z != 0 ? ~s & 15 : s;
          case 0xC, 0xE -> ra = z != 0 ? ~r & 15 : r;
          case 3 -> ra = v203 ? 14 | lss ^ 1 : 0;
          case 0xB -> ra = v203 ? r : 0;
          case 0xD -> { if (v203) { ra = r; sa = ~s & 15; } }
          case 0xF -> ra = v203 ? ~r & 15 : 0;
          default -> ra = 0;
        }
      } else {
        switch (fn) {
          case 0 -> { logic = true; fl = 15; }
          case 1 -> ra = ~r & 15;
          case 2 -> { ra = r; sa = ~s & 15; }
          case 3 -> ra = r;
          case 4 -> ra = 0;
          case 5 -> sa = ~s & 15;
          case 6 -> { ra = r; sa = 0; }
          case 7 -> { ra = ~r & 15; sa = 0; }
          case 8 -> { logic = true; fl = 0; }
          case 9 -> { logic = true; fl = ~r & s & 15; gl = fl; }
          case 0xA -> { logic = true; fl = ~(r ^ s) & 15; gl = r & s; pl = r | s; }
          case 0xB -> { logic = true; fl = r ^ s; gl = ~r & s & 15; pl = r | s; }
          case 0xC -> { logic = true; fl = r & s; gl = r & s; }
          case 0xD -> { logic = true; fl = ~(r | s) & 15; gl = fl; }
          case 0xE -> { logic = true; fl = ~(r & s) & 15; gl = r & s; }
          default -> { logic = true; fl = r | s; gl = ~(r | s) & 15; }
        }
      }
      int gi = logic ? gl : ra & sa, pi = logic ? pl : ra | sa;
      int c0 = b(gi, 0) | b(pi, 0) & cn;
      int c1 = b(gi, 1) | b(pi, 1) & b(gi, 0) | b(pi, 1) & b(pi, 0) & cn;
      int c2 = b(gi, 2) | b(pi, 2) & b(gi, 1) | b(pi, 2) & b(pi, 1) & b(gi, 0)
          | b(pi, 2) & b(pi, 1) & b(pi, 0) & cn;
      int fsum = (ra ^ sa ^ (c2 << 3 | c1 << 2 | c0 << 1 | cn)) & 15;
      int grpG = b(gi, 3) | b(pi, 3) & b(gi, 2) | b(pi, 3) & b(pi, 2) & b(gi, 1)
          | b(pi, 3) & b(pi, 2) & b(pi, 1) & b(gi, 0);
      int grpP = pi == 15 ? 1 : 0;
      int binC4 = grpG | grpP & cn;
      int dp = b(pi, 0) & b(pi, 3) | b(pi, 0) & b(gi, 2) | b(pi, 0) & b(gi, 1) & b(pi, 2);
      int dg = b(gi, 3) | b(gi, 0) & b(gi, 1) & b(pi, 2) | b(gi, 0) & b(gi, 2) | b(pi, 1) & b(gi, 2)
          | b(pi, 3) & (b(pi, 1) | b(pi, 2) | b(gi, 0));
      int decC4 = dg | dp & cn;
      int fo = fsum, c4 = binC4;
      if (v203 && special) {
        switch (dst) {
          case 1, 7 -> fo = (s & 8) != 0 ? (s - 3) & 15 : s;
          case 9 -> fo = s > 4 ? (s + 3) & 15 : s;
          case 0xB -> { fo = decC4 != 0 ? (fsum + 6) & 15 : fsum; c4 = decC4; }
          case 0xD, 0xF -> fo = binC4 != 0 ? fsum : (fsum - 6) & 15;
          default -> { }
        }
      }
      int f = logic ? fl : fo;
      int c3 = c2, ovr = c3 ^ c4;
      int s3 = b(s, 3), r3 = b(r, 3), f3 = b(f, 3);
      // flags
      int cn4 = logic ? 0 : c4, ovrR = logic ? 0 : ovr, nR = f3;
      if (spOk && mss) {
        switch (dst) {
          case 5 -> nR = z != 0 ? f3 ^ s3 : f3;
          case 8 -> { cn4 = b(q, 3) ^ b(q, 2); ovrR = b(q, 2) ^ b(q, 1); nR = b(q, 3); }
          case 0xA -> { cn4 = f3 ^ b(f, 2); ovrR = b(f, 2) ^ b(f, 1); }
          default -> { }
        }
      }
      // ALU shifter
      int y = f, s0o = f & 1, s0e = 0, s3o = f3, s3e = 0;
      int parity = par(f) ^ sio3;
      if (special) {
        switch (dst) {
          case 0, 2, 6 -> {
            int top = !mss ? sio3 : dst == 0 ? c4 : f3 ^ ovr;
            y = top << 3 | f >> 1;
            s0e = 1;
          }
          case 4 -> { s0o = parity; s0e = 1; }
          case 5 -> {
            if (mss) y = (s3 ^ f3) << 3 | f & 7;
            s0o = parity;
            s0e = 1;
          }
          case 8, 0xE -> s3e = 1;
          case 1 -> { if (v203) { y = sio3 << 3 | f >> 1; s0e = 1; } }
          case 9 -> { if (v203) { y = (f << 1 | sio0) & 15; s3e = 1; } }
          case 3, 7 -> { if (v203) { s0o = parity; s0e = 1; } }
          case 0xB, 0xD, 0xF -> { if (v203) { s3o = 0; s3e = 1; } }
          case 0xA, 0xC -> {
            y = (f << 1 | sio0) & 15;
            s3e = 1;
            if (mss) s3o = dst == 0xA ? r3 ^ f3 : (r3 ^ f3) ^ 1;
          }
          default -> { }
        }
      } else {
        switch (dst) {
          case 0, 2 -> {
            y = mss ? f3 << 3 | sio3 << 2 | f >> 1 & 3 : sio3 << 3 | f >> 1;
            s0e = 1;
          }
          case 1, 3 -> { y = sio3 << 3 | f >> 1; s0e = 1; }
          case 4, 5, 6, 7 -> { s0o = parity; s0e = 1; }
          case 8, 0xA -> {
            y = mss ? f3 << 3 | (f & 3) << 1 | sio0 : (f << 1 | sio0) & 15;
            s3e = 1;
            if (mss) s3o = b(f, 2);
          }
          case 9, 0xB -> { y = (f << 1 | sio0) & 15; s3e = 1; }
          case 0xE -> { y = sio0 * 15; s3o = sio0; s3e = 1; }
          default -> s3e = 1;
        }
      }
      int yPin = yOe ? y : (int) in[12];
      if (k == 0 && rise(in, prev, 0)) {
        int qn = switch (qop) {
          case 1 -> (int) in[19] << 3 | q >> 1;
          case 2 -> (q << 1 | (int) in[18]) & 15;
          case 3 -> f;
          default -> q;
        };
        if (in[5] == 0 && (!v203 || ienN == 0)) ram[(int) in[4]] = yPin;
        if (ienN == 0) {
          st.r[0] = qn;
          if (spOk && (dst == 0xA || dst == 0xC)) st.r[1] = r3 ^ f3;
        }
        continue;
      }
      boolean zout;
      if (v203 && in[11] != 0) zout = true;
      else if (!spOk) zout = yPin == 0;
      else zout = switch (dst) {
        case 0, 2, 6 -> lss == 0 || (q & 1) != 0;
        case 5 -> !mss || s3 != 0;
        case 8 -> q == 0;
        case 9 -> v203 ? q == 0 : yPin == 0;
        case 0xA -> q == 0 && f == 0;
        case 0xC, 0xE -> !mss || sc == 0;
        default -> yPin == 0;
      };
      boolean bcdAdd = v203 && special && dst == 0xB;
      long gnn = bcdAdd ? dg ^ 1 : mss ? nR : grpG ^ 1;
      long pno = mp ? 0 : bcdAdd ? dp ^ 1 : mss ? ovrR : grpP ^ 1;
      long wr = (v203 ? 0 : ienN) | (writeN ? 1 : 0);
      long q0e = qop == 1 || mp && dst == 1 ? 1 : 0;
      long[] o = {ramB, dbOe ? 1 : 0, y, yOe ? 1 : 0, mp ? 0 : cn4, gnn, pno, zout ? 1 : 0, wr,
                  lss, s0o, s0e, s3o, s3e, q & 1, q0e, q >> 3, qop == 2 ? 1 : 0};
      if (v203) {
        out[0] = o[0]; out[1] = o[1]; out[2] = o[2]; out[3] = o[3];
        out[4] = ramA;
        out[5] = in[6] == 0 ? 1 : 0;
        System.arraycopy(o, 4, out, 6, o.length - 4);
      } else System.arraycopy(o, 0, out, 0, o.length);
    }
  }
}
