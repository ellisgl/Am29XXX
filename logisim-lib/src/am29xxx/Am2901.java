package am29xxx;

/** Am2901 four-bit bipolar microprocessor slice (rtl/am2901*.v). */
public class Am2901 extends Chip {
  public Am2901() {
    super("Am2901", "CP I:9 A:4 B:4 D:4 CN OE_n RAM0_in RAM3_in Q0_in Q3_in"
        + " | Y:4 Y_OE F3 F_ZERO CN4 OVR P_n G_n RAM0_out RAM0_oe RAM3_out RAM3_oe"
        + " Q0_out Q0_oe Q3_out Q3_oe");
  }

  static final int CP = 0, I = 1, A = 2, B = 3, D = 4, CN = 5, OE_n = 6, RAM0 = 7, RAM3 = 8,
      Q0 = 9, Q3 = 10;

  @Override
  protected ChipState newState() {
    return new ChipState(1, 16);        // r[0] = Q, m[0] = RAM
  }

  /** The ALU: {F, CN4, OVR, P_n, G_n} for function fn. */
  static int[] alu(int fn, int r, int s, int cn) {
    boolean invR = fn == 1 || fn == 5 || fn == 6, invS = fn == 2;
    int rc = (invR ? ~r : r) & 15, sc = (invS ? ~s : s) & 15;
    int p = rc | sc, g = rc & sc;
    int[] P = new int[4], G = new int[4];
    for (int i = 0; i < 4; i++) {
      P[i] = p >> i & 1;
      G[i] = g >> i & 1;
    }
    int allP = p == 15 ? 1 : 0, anyG = g != 0 ? 1 : 0;
    int gen = G[3] | P[3] & G[2] | P[3] & P[2] & G[1] | P[3] & P[2] & P[1] & G[0];
    int c4 = gen | allP & cn;
    int c3 = G[2] | P[2] & G[1] | P[2] & P[1] & G[0] | P[2] & P[1] & P[0] & cn;
    int c2 = G[1] | P[1] & G[0] | P[1] & P[0] & cn;
    int c1 = G[0] | P[0] & cn;
    int[] np = new int[4], ng = new int[4];
    for (int i = 0; i < 4; i++) {
      np[i] = P[i] ^ 1;
      ng[i] = G[i] ^ 1;
    }
    int x2 = np[2] | ng[2] & np[1] | ng[2] & ng[1] & np[0] | ng[2] & ng[1] & ng[0] & cn;
    int x3 = np[3] | ng[3] & np[2] | ng[3] & ng[2] & np[1] | ng[3] & ng[2] & ng[1] & np[0]
        | ng[3] & ng[2] & ng[1] & ng[0] & cn;
    switch (fn) {
      case 0, 1, 2:
        return new int[] {(rc ^ sc ^ (c3 << 3 | c2 << 2 | c1 << 1 | cn)) & 15, c4, c3 ^ c4,
                          allP ^ 1, gen ^ 1};
      case 3:
        return new int[] {(r | s) & 15, (allP ^ 1) | cn, (allP ^ 1) | cn, 0, allP};
      case 4, 5:
        return new int[] {rc & sc, anyG | cn, anyG | cn, 0, anyG ^ 1};
      default: {
        int t = G[3] | P[3] & G[2] | P[3] & P[2] & G[1];
        return new int[] {~(rc ^ sc) & 15, (t | allP & (G[0] | cn ^ 1)) ^ 1, x2 ^ x3, anyG,
                          t | allP};
      }
    }
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] ram = s.m[0];
    int i = (int) in[I], src = i & 7, fn = i >> 3 & 7, dest = i >> 6 & 7;
    int a = (int) ram[(int) in[A]], b = (int) ram[(int) in[B]], q = (int) s.r[0];
    int d = (int) in[D];
    boolean ramWe = (dest & 6) != 0, dn = dest == 4 || dest == 5, upS = dest >= 6;
    boolean qLoad = dest == 0, qShift = dest == 4 || dest == 6;
    int r = (src & 4) != 0 && (src & 3) != 0 ? d : (src & 6) != 0 ? 0 : a;
    int sv = switch (src) {
      case 1, 3 -> b;
      case 4, 5 -> a;
      case 7 -> 0;
      default -> q;
    };
    int[] al = alu(fn, r, sv, (int) in[CN]);
    int f = al[0];
    if (rise(in, prev, CP)) {
      int ramd = dn ? (int) in[RAM3] << 3 | f >> 1 : upS ? (f << 1 | (int) in[RAM0]) & 15 : f;
      int qn = qLoad ? f
          : qShift && dn ? (int) in[Q3] << 3 | q >> 1
          : qShift && upS ? (q << 1 | (int) in[Q0]) & 15 : q;
      if (ramWe) ram[(int) in[B]] = ramd;
      s.r[0] = qn;
      // outputs after the edge: re-evaluate with the new state
      a = (int) ram[(int) in[A]];
      b = (int) ram[(int) in[B]];
      q = qn;
      r = (src & 4) != 0 && (src & 3) != 0 ? d : (src & 6) != 0 ? 0 : a;
      sv = switch (src) {
        case 1, 3 -> b;
        case 4, 5 -> a;
        case 7 -> 0;
        default -> q;
      };
      al = alu(fn, r, sv, (int) in[CN]);
      f = al[0];
    }
    long[] o = {dest == 2 ? a : f, in[OE_n] ^ 1, f >> 3, f == 0 ? 1 : 0, al[1], al[2], al[3],
                al[4], f & 1, dn ? 1 : 0, f >> 3, upS ? 1 : 0, q & 1, dn ? 1 : 0, q >> 3,
                upS ? 1 : 0};
    System.arraycopy(o, 0, out, 0, o.length);
  }
}
