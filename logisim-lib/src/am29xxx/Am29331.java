package am29xxx;

/** Am29331 sixteen-bit microprogram sequencer (rtl/am29331*.v). */
public class Am29331 extends Chip {
  public Am29331() {
    super("Am29331", "CP RST_n I:6 S:4 T:12 M:16 A:16 D_in:16 Y_in:16 CIN_n FC INTR INTEN"
        + " INTA_n_in HOLD OED SLAVE AFULL_in EQUAL_in | D_out:16 D_oe Y_out:16 Y_oe INTA_n_out"
        + " INTA_n_oe AFULL_out AFULL_oe EQUAL_out EQUAL_oe ERROR");
  }

  static final int AR = 0, CNT = 1, SP = 2, TOS = 3, INTPUSH = 4, IRAR = 5, R = 6, COMPEN = 7;

  @Override
  protected ChipState newState() {
    return new ChipState(8, 32);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState st) {
    long[] r = st.r, mem = st.m[0];
    boolean rst = in[1] == 0, run = in[14] == 0, go = run && !rst;
    long t = in[4], d = in[7], yIn = in[8];
    int tn = (int) (t >> 8);
    int c = tn & 1, n = tn >> 1 & 1, v = tn >> 2 & 1, z = tn >> 3 & 1;
    int tl = ((n ^ v) | z) << 3 | (n ^ v) << 2 | (c ^ 1 | z) << 1 | (c | z);
    long tests = (long) tl << 12 | t;
    boolean test = (tests >> in[3] & 1) != 0;
    int inst = in[10] != 0 ? 0x30 : (int) in[2];
    for (int k = 0; k < 2; k++) {
      long cnt = r[CNT], tos = r[TOS], ar = r[AR];
      int sp = (int) r[SP];
      boolean cIs1 = cnt == 1;
      // instruction decode
      boolean cond = (test || (inst & 32) != 0) ^ (inst & 16) != 0;
      int kk = inst & 3, ysel = 0, psel = 0, csel = 0;
      boolean push = false, pop = false, tosC = false, resetSp = false, compSet = false;
      boolean compClr = false, dTos = inst == 0x34;
      if ((inst >> 4) != 3) {
        if ((inst >> 2 & 3) != 3) {
          int y = (inst >> 2 & 3) + 1;
          switch (kk) {
            case 0 -> { if (cond) ysel = y; }
            case 1 -> { if (cond) { ysel = y; push = true; } }
            case 2 -> { if (cond) { ysel = y; pop = true; } }
            default -> { csel = 4; if (cond && !cIs1) ysel = y; }
          }
        } else {
          switch (kk) {
            case 0 -> { if (cond) ysel = 4; else pop = true; }
            case 1 -> { if (cond) { ysel = 4; pop = true; push = true; } }
            case 2 -> { if (cond) { ysel = 4; pop = true; } }
            default -> { csel = 4; if (cond && !cIs1) ysel = 4; else pop = true; }
          }
        }
      } else {
        switch (inst & 15) {
          case 1 -> { push = true; csel = 1; }
          case 2 -> csel = 4;
          case 3 -> push = true;
          case 4 -> pop = true;
          case 5 -> { push = true; psel = 1; }
          case 6 -> resetSp = true;
          case 7 -> { push = true; csel = 2; }
          case 8 -> { pop = true; csel = 3; }
          case 9 -> { push = true; psel = 2; }
          case 10 -> { tosC = true; csel = 3; }
          case 11 -> { push = true; psel = 2; csel = 1; }
          case 12 -> csel = 1;
          case 13 -> csel = 2;
          case 14 -> compSet = true;
          case 15 -> compClr = true;
          default -> { }
        }
      }
      long inc = (ar + (in[9] ^ 1)) & 0xFFFF;
      long dm = d & 0xFFF0 | in[5] >> 4 * (d & 3) & 15;
      long addr;
      if (rst) addr = 0;
      else addr = switch (ysel) {
        case 1 -> d;
        case 2 -> in[6];
        case 3 -> dm;
        case 4 -> tos;
        default -> inc;
      };
      boolean intAcc = in[11] != 0 && in[12] != 0 && !rst && run;
      long next = intAcc ? yIn : addr;
      boolean intPush = r[INTPUSH] != 0, pushAll = push || intPush;
      if (k == 0 && rise(in, prev, 0)) {
        long cntNext = switch (csel) {
          case 1 -> d;
          case 2 -> in[6];
          case 3 -> tos;
          case 4 -> (cnt - 1) & 0xFFFF;
          default -> cnt;
        };
        long pushv = intPush ? r[IRAR] : psel == 1 ? d : psel == 2 ? cnt : inc;
        if (run) {
          r[INTPUSH] = intAcc ? 1 : 0;
          r[IRAR] = rst ? 0 : addr;
          r[AR] = next;
          if (rst || resetSp) r[SP] = 0;
          else if (pushAll && !pop) r[SP] = (sp + 1) & 63;
          else if (pop && !pushAll) r[SP] = (sp - 1) & 63;
          if (rst || compClr) r[COMPEN] = 0;
          else if (compSet) { r[R] = d; r[COMPEN] = 1; }
        }
        if (go) {
          r[CNT] = cntNext;
          if (pushAll) {
            if (!pop) mem[(sp - 1) & 31] = tos;
            r[TOS] = pushv;
          } else if (pop) r[TOS] = mem[(sp - 2) & 31];
          else if (tosC) r[TOS] = cnt;
        }
        continue;
      }
      long dOut = dTos && !rst ? tos : sp;
      boolean equal = !rst && r[COMPEN] != 0 && next == r[R];
      boolean afull = sp >= 28;
      boolean enY = run && !intAcc, enD = in[15] != 0 && !rst && run, enC = run;
      boolean slave = in[16] != 0;
      int cOwn = (intAcc ? 0 : 4) | (afull ? 2 : 0) | (equal ? 1 : 0);
      int cPin = (int) (in[13] << 2 | in[17] << 1 | in[18]);
      boolean error = enY && addr != yIn || enD && dOut != d || enC && cOwn != cPin;
      long cs = enC && !slave ? 1 : 0;
      long[] o = {dOut, enD && !slave ? 1 : 0, addr, enY && !slave ? 1 : 0, intAcc ? 0 : 1, cs,
                  afull ? 1 : 0, cs, equal ? 1 : 0, cs, error ? 1 : 0};
      System.arraycopy(o, 0, out, 0, o.length);
    }
  }
}
