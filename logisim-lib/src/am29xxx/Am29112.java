package am29xxx;

/** Am29112 eight-bit interruptible microprogram sequencer (rtl/am29112*.v). */
public class Am29112 extends Chip {
  public Am29112() {
    super("Am29112", "CP RST I:5 MODE:2 CC_n CCEN POL M:4 HOLD UINTR_n MINTR_n INTD LSS D_in:8"
        + " Y_in:8 ACIO_in PCIO_in CIO_in CZIO_in | MINTA_n STKERR D_out:8 D_oe Y_out:8 Y_oe"
        + " ACIO_out ACIO_oe PCIO_out PCIO_oe CIO_out CIO_oe CZIO_out CZIO_oe");
  }

  static final int CR = 0, CNT = 1, DW = 2, INTVECT = 3, PC = 4, INTRTN = 5, SP = 6, OVF = 7,
      UNF = 8, IDF = 9, MACK = 10, MACKD = 11, PEND = 12, UINTR = 13;

  @Override
  protected ChipState newState() {
    return new ChipState(14, 33);
  }

  static final int Y_PC = 0, Y_D = 1, Y_TOS = 2, Y_SUM = 3, Y_MW = 4, Y_ZERO = 5;

  /** The PLA (am29112_pla.v). */
  static final class Pla {
    int ysel = Y_PC, pushV;
    boolean selUp, decReq, rel, relNeg, ldLo, ldUp, ldTosCnt, ldDwD, ldDwTos, ldCr, ldIntv;
    boolean enInt, disInt, intReset, dOutEn, pop, push, spClr;

    Pla(int i, boolean pass, boolean zeroSel, boolean enough, boolean spEmpty, int pc, int cnt,
        int dw, int d) {
      pushV = pc;
      switch (i) {
        case 0 -> { ysel = Y_ZERO; spClr = true; intReset = true; }
        case 1 -> { if (pass) { push = true; pushV = d; } else ldCr = true; }
        case 2 -> { pop = true; dOutEn = pass; }
        case 3 -> { if (pass) ysel = Y_D; }
        case 4 -> { if (pass) { ysel = Y_D; push = true; } }
        case 5 -> { if (pass) ysel = Y_MW; }
        case 6 -> { if (pass) { ysel = Y_MW; push = true; } }
        case 7 -> { if (pass) { ysel = Y_TOS; pop = true; } }
        case 8 -> { push = true; ldLo = pass; }
        case 9 -> { ldLo = true; push = pass; pushV = cnt; }
        case 10 -> { pop = true; ldLo = true; ldTosCnt = true; }
        case 11 -> { if (pass) spClr = true; else ldIntv = true; }
        case 12 -> {
          selUp = pass; decReq = true;
          if (zeroSel) pop = true; else ysel = Y_TOS;
        }
        case 13 -> {
          selUp = pass; decReq = true;
          if (!zeroSel) ysel = Y_D;
        }
        case 14 -> { if (pass) pop = true; else ysel = Y_TOS; }
        case 15 -> { if (pass) enInt = true; else disInt = true; }
        case 16, 17 -> {
          selUp = (i & 1) != 0; decReq = true;
          if (pass) pop = true;
          else if (!zeroSel) ysel = Y_TOS;
          else { ysel = Y_D; pop = true; }
        }
        case 18 -> {
          if (pass) { if (!enough) { ysel = Y_TOS; pop = true; } }
          else if (!spEmpty) ysel = Y_D;
        }
        case 19 -> { pop = true; ysel = pass ? Y_D : Y_TOS; }
        case 20 -> { pop = true; push = true; ysel = pass ? Y_D : Y_TOS; }
        case 21 -> { if (pass) ysel = Y_SUM; }
        case 22 -> { if (pass) { ysel = Y_SUM; push = true; } }
        case 23 -> { if (pass) { ysel = Y_D; pop = true; } }
        case 24 -> { push = true; ldUp = pass; }
        case 25 -> { ldUp = true; push = pass; pushV = cnt; }
        case 26 -> {
          pop = true;
          if (pass) { ldUp = true; ldTosCnt = true; } else ldDwTos = true;
        }
        case 27 -> { ldDwD = true; push = pass; pushV = dw; }
        default -> {
          rel = true; relNeg = (i & 1) != 0;
          if (pass) { ysel = Y_SUM; push = (i & 2) != 0; }
        }
      }
    }
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState st) {
    long[] r = st.r, mem = st.m[0];
    boolean rst = in[1] != 0, lss = in[12] != 0, hold = in[8] != 0;
    int i = (int) in[2], mode = (int) in[3], d = (int) in[13];
    boolean ext = mode == 1;
    boolean pass = ((in[5] | in[4] ^ 1) ^ in[6]) != 0;
    for (int k = 0; k < 2; k++) {
      int cr = (int) r[CR], cnt = (int) r[CNT], dw = (int) r[DW], pc = (int) r[PC];
      int sp = (int) r[SP];
      boolean vec = ((cr & 4) != 0 ? r[MACK] : r[MACKD]) != 0;
      boolean uint = r[UINTR] != 0 && !vec && !rst;
      boolean run = !rst && !uint && (mode & 2) == 0;
      int space = 33 - sp;
      boolean enough = space >= (d & 63);
      int tos = (int) mem[sp == 0 ? 0 : sp - 1];
      boolean selUp = i == 12 || i == 13 ? pass : (i == 16 || i == 17) && (i & 1) != 0;
      boolean myZero = cnt == 0, cio = in[17] != 0, czio = in[18] != 0;
      boolean zeroSel = lss ? (ext ? czio : selUp ? czio : myZero)
          : (ext ? myZero && cio : selUp ? myZero : cio);
      Pla p = new Pla(i, pass, zeroSel, enough, sp == 0, pc, cnt, dw, d);
      int dwe = Math.min(dw, 8), dmask = dwe == 8 ? 0xFF : (1 << dwe) - 1;
      int disp = d & dmask | (p.relNeg ? ~dmask & 0xFF : 0);
      boolean mwEn = (cr & 2) != 0;
      int addA = p.rel ? pc : d, addB = p.rel ? disp : mwEn ? (int) in[7] : 0;
      int mw = mwEn ? d & 0xF0 | (int) in[7] : d;
      int s9 = addA + addB + (lss ? 0 : (int) in[15]);
      int cmux;
      if (rst) cmux = 0;
      else if (uint) cmux = (int) r[INTVECT];
      else if (!run) cmux = pc;
      else cmux = switch (p.ysel) {
        case Y_D -> d;
        case Y_TOS -> tos;
        case Y_SUM -> s9 & 0xFF;
        case Y_MW -> mw;
        case Y_ZERO -> 0;
        default -> pc;
      };
      int ybus = vec && !hold ? (int) in[14] : cmux;
      int ci = !hold && (lss || in[16] != 0) ? 1 : 0;
      int i9 = ybus + ci;
      boolean pend = r[PEND] != 0;
      boolean stPop = !pend && run && p.pop, stPush = pend || run && p.push;
      int stDin = pend ? (int) r[INTRTN] : p.pushV;
      boolean stSpClr = run && p.spClr;
      int sp1 = stPop && sp != 0 ? sp - 1 : sp;
      boolean full = sp1 == 33;
      int waddr = full ? 32 : sp1;
      if (k == 0 && rise(in, prev, 0)) {
        boolean ireset = run && p.intReset;
        if (rst) {
          r[IDF] = 1; r[MACK] = 0; r[MACKD] = 0; r[PEND] = 0; r[UINTR] = 0;
        } else {
          boolean idfNext = uint || !(run && p.enInt) && (run && p.disInt || r[IDF] != 0);
          long mack = r[MACK];
          r[IDF] = idfNext ? 1 : 0;
          r[MACK] = in[10] == 0 && in[11] == 0 && !idfNext && !ireset
              && ((cr & 1) == 0 || space >= 5) ? 1 : 0;
          r[MACKD] = mack != 0 && !ireset ? 1 : 0;
          r[PEND] = vec && !ireset ? 1 : 0;
          r[UINTR] = !ireset && (in[9] == 0 || r[UINTR] != 0 && vec) ? 1 : 0;
        }
        if (rst || ireset) r[CR] = 5 | (lss ? 2 : 0);
        else if (run && p.ldCr) r[CR] = d & 7;
        boolean ownLo = lss || ext, ownUp = !lss || ext;
        boolean decMine = ext ? lss || cio : selUp ? !lss : lss;
        boolean doDec = run && p.decReq && !zeroSel && decMine;
        boolean doLd = run && (p.ldLo && ownLo || p.ldUp && ownUp);
        if (doLd) r[CNT] = p.ldTosCnt ? tos : d;
        else if (doDec) r[CNT] = (cnt - 1) & 0xFF;
        if (run && p.ldDwD) r[DW] = d & 15;
        else if (run && p.ldDwTos) r[DW] = tos & 15;
        if (run && p.ldIntv) r[INTVECT] = d;
        r[PC] = i9 & 0xFF;
        r[INTRTN] = cmux;
        if (rst) {
          r[SP] = 0; r[OVF] = 0; r[UNF] = 0;
        } else {
          r[SP] = stSpClr ? 0 : stPush && !full ? sp1 + 1 : sp1;
          r[OVF] = r[OVF] != 0 && !stPop || stPush && full ? 1 : 0;
          r[UNF] = (r[UNF] != 0 || stPop && sp == 0) && !stPush ? 1 : 0;
        }
        if (stPush && !rst) mem[waddr] = stDin;
        continue;
      }
      long l = lss ? 1 : 0;
      long[] o = {r[MACK] ^ 1, r[OVF] | r[UNF], tos, run && p.dOutEn ? 1 : 0, cmux,
                  !hold && !vec ? 1 : 0, s9 >> 8, l, i9 >> 8, l, myZero ? 1 : 0, l,
                  zeroSel ? 1 : 0, l ^ 1};
      System.arraycopy(o, 0, out, 0, o.length);
    }
  }
}
