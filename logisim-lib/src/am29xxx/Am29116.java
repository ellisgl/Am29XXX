package am29xxx;

/** Am29116 sixteen-bit bipolar microprogrammable microprocessor (rtl/am29116*.v). */
public class Am29116 extends Chip {
  public Am29116() {
    super("Am29116", "I:16 IEN_n SRE_n DLE OEy_n OEt CP Tin:4 Yin:16 | Tout:4 Yout:16 CT");
  }

  protected Am29116(String name, String pins) {
    super(name, pins);
  }

  static final int PHASE2 = 0, HELD = 1, ACC = 2, ST = 3, DHELD = 4;

  @Override
  protected ChipState newState() {
    return new ChipState(5, 32);
  }

  // ALU ops, sources, functions, carry-ins and fills (am29116_defs.vh)
  static final int SUBR = 0, SUBRC = 1, SUBS = 2, SUBSC = 3, ADD = 4, ADDC = 5, AND = 6, NAND = 7,
      EXOR = 8, NOR = 9, OR = 10, EXNOR = 11, PASS = 12;
  static final int S_RAM = 0, S_ACC = 1, S_D = 2, S_I = 3, S_ZERO = 4, S_D0E = 5, S_DSE = 6,
      S_P2N = 7, S_NP2N = 8, S_STATUS = 9, S_ONES = 10;
  static final int F_ALU = 0, F_SHIFT = 1, F_ROT = 2, F_MERGE = 3, F_COMP = 4, F_PRIO = 5,
      F_CRCF = 6, F_CRCR = 7;
  static final int C0 = 0, C1 = 1, CQC = 2;
  static final int FL0 = 0, FL1 = 1, FLLINK = 2, FLQC = 3, FLNXV = 4;
  static final int B_TST = 0, B_RST = 1, B_SET = 2, B_A2N = 3, B_S2N = 4, B_LD = 5, B_LDC = 6;

  /** The decoder (am29116_decoder.v). */
  static final class Dec {
    boolean valid = true, imm, test, byt, shUp, wrRam, wrAcc, wrSt, ldFlags, zZero, ldLink;
    int srcR = S_ZERO, srcS = S_ZERO, srcU = S_ZERO, fn = F_ALU, aluOp = PASS, cin = C0;
    int fill = FL0, stSet, stClr;
    final int a, b, c;

    void singleOp() {
      srcS = S_ZERO;
      ldFlags = true;
      switch (a & 3) {
        case 0 -> aluOp = PASS;
        case 1 -> aluOp = NOR;
        case 2 -> { aluOp = ADD; cin = C1; }
        default -> { aluOp = SUBR; cin = C1; }
      }
    }

    void twoOp() {
      aluOp = b;
      ldFlags = true;
      cin = switch (b) {
        case 0, 2 -> C1;
        case 1, 3, 5 -> CQC;
        default -> C0;
      };
      if (b > 11) valid = false;
    }

    void shiftOp() {
      fn = F_SHIFT;
      ldFlags = true;
      ldLink = true;
      switch (b) {
        case 0 -> { shUp = true; fill = FL0; }
        case 1 -> { shUp = true; fill = FL1; }
        case 2 -> { shUp = true; fill = FLLINK; }
        case 4 -> { shUp = false; fill = FL0; }
        case 5 -> { shUp = false; fill = FL1; }
        case 6 -> { shUp = false; fill = FLLINK; }
        case 7 -> { shUp = false; fill = FLQC; }
        case 8 -> { shUp = false; fill = FLNXV; }
        default -> valid = false;
      }
    }

    void bitOp(int kind) {
      ldFlags = true;
      switch (kind) {
        case B_TST -> { aluOp = AND; srcS = S_P2N; }
        case B_RST -> { aluOp = AND; srcS = S_NP2N; }
        case B_SET -> { aluOp = OR; srcS = S_P2N; zZero = true; }
        case B_A2N -> { aluOp = ADD; srcS = S_P2N; cin = C0; }
        case B_S2N -> { aluOp = SUBS; srcS = S_P2N; cin = C1; }
        case B_LD -> { aluOp = PASS; srcR = S_P2N; zZero = true; }
        default -> { aluOp = PASS; srcR = S_NP2N; zZero = true; }
      }
    }

    void nrDest4() {
      switch (c) {
        case 0 -> { }
        case 1 -> wrAcc = true;
        case 4 -> wrSt = true;
        case 5 -> { wrAcc = true; wrSt = true; }
        default -> valid = false;
      }
    }

    void nrDest2() {
      switch (c) {
        case 0 -> { }
        case 1 -> wrAcc = true;
        default -> valid = false;
      }
    }

    void prioMask() {
      switch (a) {
        case 8 -> srcS = S_ACC;
        case 10 -> srcS = S_ZERO;
        case 11 -> { srcS = S_I; imm = true; }
        default -> valid = false;
      }
    }

    static int stMask(int code) {
      return switch (code) {
        case 3 -> 0x0F;
        case 5 -> 0x10;
        case 6 -> 0x20;
        case 9 -> 0x40;
        case 10 -> 0x80;
        default -> 0;
      };
    }

    Dec(int i) {
      int quad = i >> 13 & 3;
      a = i >> 9 & 15;
      b = i >> 5 & 15;
      c = i & 31;
      boolean i15 = (i & 0x8000) != 0;
      byt = !i15;
      switch (quad) {
        case 0 -> {
          if (b == 12 || b == 14 || b == 15) {
            fn = F_ROT; srcU = S_RAM; ldFlags = true;
            if (b == 12) wrAcc = true;
            else if (b == 15) wrRam = true;
          } else {
            twoOp();
            switch (a) {
              case 0 -> { srcR = S_RAM; srcS = S_ACC; wrAcc = true; }
              case 2 -> { srcR = S_RAM; srcS = S_I; wrAcc = true; imm = true; }
              case 3 -> { srcR = S_D; srcS = S_RAM; wrAcc = true; }
              case 8 -> { srcR = S_RAM; srcS = S_ACC; }
              case 10 -> { srcR = S_RAM; srcS = S_I; imm = true; }
              case 11 -> { srcR = S_D; srcS = S_RAM; }
              case 12 -> { srcR = S_RAM; srcS = S_ACC; wrRam = true; }
              case 14 -> { srcR = S_RAM; srcS = S_I; wrRam = true; imm = true; }
              case 15 -> { srcR = S_D; srcS = S_RAM; wrRam = true; }
              default -> valid = false;
            }
          }
        }
        case 1 -> {
          ldFlags = true;
          switch (b) {
            case 0 -> { fn = F_ROT; srcU = S_ACC; wrRam = true; }
            case 1 -> { fn = F_ROT; srcU = S_D; wrRam = true; }
            case 2 -> { fn = F_COMP; srcU = S_D; srcR = S_ACC; srcS = S_I; imm = true; }
            case 3 -> { fn = F_COMP; srcU = S_D; srcR = S_RAM; srcS = S_I; imm = true; }
            case 4 -> { fn = F_COMP; srcU = S_D; srcR = S_RAM; srcS = S_ACC; }
            case 5 -> { fn = F_COMP; srcU = S_RAM; srcR = S_ACC; srcS = S_I; imm = true; }
            case 7 -> { fn = F_MERGE; srcU = S_D; srcR = S_ACC; srcS = S_I; wrAcc = true; imm = true; }
            case 8 -> { fn = F_MERGE; srcU = S_D; srcR = S_ACC; srcS = S_RAM; wrAcc = true; }
            case 9 -> { fn = F_MERGE; srcU = S_D; srcR = S_RAM; srcS = S_I; wrRam = true; imm = true; }
            case 10 -> { fn = F_MERGE; srcU = S_D; srcR = S_RAM; srcS = S_ACC; wrRam = true; }
            case 12 -> { fn = F_MERGE; srcU = S_ACC; srcR = S_RAM; srcS = S_I; wrRam = true; imm = true; }
            case 14 -> { fn = F_MERGE; srcU = S_RAM; srcR = S_ACC; srcS = S_I; wrAcc = true; imm = true; }
            default -> valid = false;
          }
        }
        case 2 -> {
          if ((b >> 2) == 3) {
            srcR = S_RAM;
            wrRam = true;
            bitOp(switch (b & 3) {
              case 0 -> B_LD;
              case 1 -> B_LDC;
              case 2 -> B_A2N;
              default -> B_S2N;
            });
          } else switch (a) {
            case 12, 13, 14, 15 -> {
              singleOp();
              switch (b) {
                case 0 -> { srcR = S_RAM; wrAcc = true; }
                case 2 -> srcR = S_RAM;
                case 3 -> { srcR = S_RAM; wrSt = true; }
                case 4 -> { srcR = S_ACC; wrRam = true; }
                case 6 -> { srcR = S_D; wrRam = true; }
                case 7 -> { srcR = S_I; wrRam = true; imm = true; }
                case 8 -> { srcR = S_ZERO; wrRam = true; }
                case 9 -> { srcR = S_D0E; wrRam = true; }
                case 10 -> { srcR = S_DSE; wrRam = true; }
                case 11 -> { srcR = S_RAM; wrRam = true; }
                default -> valid = false;
              }
            }
            case 1 -> { twoOp(); srcR = S_D; srcS = S_ACC; wrRam = true; }
            case 2 -> { twoOp(); srcR = S_ACC; srcS = S_I; wrRam = true; imm = true; }
            case 5 -> { twoOp(); srcR = S_D; srcS = S_I; wrRam = true; imm = true; }
            case 6 -> {
              if (b == 3 || b == 9) {
                if (!i15) valid = false;
                fn = b == 3 ? F_CRCF : F_CRCR;
                srcR = S_RAM; srcS = S_ACC;
                wrRam = true; ldFlags = true; ldLink = true;
              } else {
                shiftOp(); srcU = S_RAM; wrRam = true;
              }
            }
            case 7 -> {
              if (b == 10) {
                srcR = S_STATUS; wrRam = true;
              } else {
                shiftOp(); srcU = S_D; wrRam = true;
              }
            }
            case 8, 10, 11 -> {
              fn = F_PRIO; ldFlags = true;
              switch (b) {
                case 7, 9 -> {
                  srcR = b == 7 ? S_ACC : S_D;
                  srcS = S_RAM;
                  if (a == 8) wrAcc = true;
                  else if (a != 10) wrRam = true;
                }
                case 0 -> { prioMask(); srcR = S_RAM; wrAcc = true; }
                case 2 -> { prioMask(); srcR = S_RAM; }
                case 3 -> { prioMask(); srcR = S_RAM; wrRam = true; }
                case 4 -> { prioMask(); srcR = S_ACC; wrRam = true; }
                case 6 -> { prioMask(); srcR = S_D; wrRam = true; }
                default -> valid = false;
              }
            }
            default -> valid = false;
          }
        }
        default -> {
          if (b == 13 || b == 14 || b == 15) {
            srcR = S_RAM;
            if (b == 13) { bitOp(B_SET); wrRam = true; }
            else if (b == 14) { bitOp(B_RST); wrRam = true; }
            else bitOp(B_TST);
          } else if (b == 12) {
            switch (c) {
              case 0b11000 -> { fn = F_ROT; srcU = S_D; ldFlags = true; }
              case 0b11001 -> { fn = F_ROT; srcU = S_D; ldFlags = true; wrAcc = true; }
              case 0b11100 -> { fn = F_ROT; srcU = S_ACC; ldFlags = true; }
              case 0b11101 -> { fn = F_ROT; srcU = S_ACC; ldFlags = true; wrAcc = true; }
              case 0b00000 -> { srcR = S_ACC; bitOp(B_TST); }
              case 0b00001 -> { srcR = S_ACC; bitOp(B_RST); wrAcc = true; }
              case 0b00010 -> { srcR = S_ACC; bitOp(B_SET); wrAcc = true; }
              case 0b00100 -> { srcR = S_ACC; bitOp(B_A2N); wrAcc = true; }
              case 0b00101 -> { srcR = S_ACC; bitOp(B_S2N); wrAcc = true; }
              case 0b00110 -> { bitOp(B_LD); wrAcc = true; }
              case 0b00111 -> { bitOp(B_LDC); wrAcc = true; }
              case 0b10000 -> { srcR = S_D; bitOp(B_TST); }
              case 0b10001 -> { srcR = S_D; bitOp(B_RST); }
              case 0b10010 -> { srcR = S_D; bitOp(B_SET); }
              case 0b10100 -> { srcR = S_D; bitOp(B_A2N); }
              case 0b10101 -> { srcR = S_D; bitOp(B_S2N); }
              case 0b10110 -> bitOp(B_LD);
              case 0b10111 -> bitOp(B_LDC);
              default -> valid = false;
            }
          } else switch (a) {
            case 12, 13, 14, 15 -> {
              singleOp();
              switch (b) {
                case 4 -> srcR = S_ACC;
                case 6 -> srcR = S_D;
                case 7 -> { srcR = S_I; imm = true; }
                case 8 -> srcR = S_ZERO;
                case 9 -> srcR = S_D0E;
                case 10 -> srcR = S_DSE;
                default -> valid = false;
              }
              nrDest4();
            }
            case 1 -> { twoOp(); srcR = S_D; srcS = S_ACC; nrDest4(); }
            case 2 -> { twoOp(); srcR = S_ACC; srcS = S_I; nrDest4(); imm = true; }
            case 5 -> { twoOp(); srcR = S_D; srcS = S_I; nrDest4(); imm = true; }
            case 6 -> { shiftOp(); srcU = S_ACC; nrDest2(); }
            case 7 -> {
              if (b == 10) { srcR = S_STATUS; nrDest2(); }
              else { shiftOp(); srcU = S_D; nrDest2(); }
            }
            case 8, 9, 10, 11 -> {
              if (b == 10) {
                if (i15) valid = false;
                switch (a) {
                  case 8 -> { if (c != 0) valid = false; }
                  case 9 -> { test = true; if ((c & 1) != 0 || (c >> 1) > 11) valid = false; }
                  case 10 -> { stClr = stMask(c); srcR = S_ZERO; if (stClr == 0) valid = false; }
                  default -> { stSet = stMask(c); srcR = S_ONES; if (stSet == 0) valid = false; }
                }
              } else if (a != 9 && (b == 4 || b == 6)) {
                fn = F_PRIO; ldFlags = true;
                prioMask();
                srcR = b == 4 ? S_ACC : S_D;
                nrDest2();
              } else valid = false;
            }
            default -> valid = false;
          }
        }
      }
      if (!valid) {
        imm = test = wrRam = wrAcc = wrSt = ldFlags = ldLink = false;
        stSet = stClr = 0;
      }
    }
  }

  static int bit(int v, int i) {
    return v >> i & 1;
  }

  /**
   * One evaluation of the core with D latch output dlatch: returns {Tout, Y, CT} (before the
   * edge) and, on an edge, clocks the registers.
   */
  static int[] core(boolean edge, int i, long ienN, long sreN, long oet, long tin, int dq,
                    ChipState st) {
    long[] r = st.r, ram = st.m[0];
    int instr = r[PHASE2] != 0 ? (int) r[HELD] : i;
    Dec d = new Dec(instr);
    boolean phase2 = r[PHASE2] != 0;
    boolean commit = d.valid && ienN == 0 && !(d.imm && !phase2);
    int addr = instr & 31, n = instr >> 9 & 15, s8 = (int) r[ST];
    int ramQ = (int) ram[addr], accQ = (int) r[ACC];
    int p2n = 1 << n;
    int[] src = {ramQ, accQ, dq, i, 0, dq & 0xFF, (byte) dq & 0xFFFF, p2n, ~p2n & 0xFFFF, s8, 0xFFFF,
                 0, 0, 0, 0, 0};
    int rv = src[d.srcR], sv = src[d.srcS], u = src[d.srcU];
    boolean byt = d.byt;
    // barrel shifter
    int rotU = byt ? (u & 0xFF00) | ((((u & 0xFF) * 0x101) << (n & 7)) >> 8 & 0xFF)
        : (int) ((((long) u << 16 | u) << n) >> 16 & 0xFFFF);
    // priority encoder
    int pd = rv & ~sv & 0xFFFF, code = 0;
    for (int k = 0; k < 16; k++) if ((pd >> k & 1) != 0 && (!byt || k < 8)) code = (byt ? 8 : 16) - k;
    // shifter
    int fill = switch (d.fill) {
      case FL1 -> 1;
      case FLLINK -> bit(s8, 4);
      case FLQC -> bit(s8, 1);
      case FLNXV -> bit(s8, 2) ^ bit(s8, 3);
      default -> 0;
    };
    int shifted, shLink;
    if (!byt) {
      shifted = d.shUp ? (u << 1 | fill) & 0xFFFF : fill << 15 | u >> 1;
      shLink = d.shUp ? bit(u, 15) : u & 1;
    } else if (d.shUp) {
      shifted = (u & 0x7F) << 9 | bit(u, 7) << 8 | (u & 0x7F) << 1 | fill;
      shLink = bit(u, 7);
    } else {
      int lo = fill << 7 | (u & 0xFF) >> 1;
      shifted = lo << 8 | lo;
      shLink = u & 1;
    }
    int crcf = (rv << 1 & 0xFFFF) ^ (bit(s8, 4) ^ bit(rv, 15)) * sv;
    int crcr = (rv >> 1) ^ (bit(s8, 4) ^ (rv & 1)) * sv;
    int fnOut, linkIn = shLink;
    switch (d.fn) {
      case F_SHIFT -> fnOut = shifted;
      case F_ROT -> fnOut = rotU;
      case F_MERGE -> fnOut = rv & ~sv | rotU & sv;
      case F_COMP -> fnOut = (rv ^ rotU) & ~sv & 0xFFFF;
      case F_PRIO -> fnOut = code;
      case F_CRCF -> { fnOut = crcf; linkIn = bit(rv, 15); }
      case F_CRCR -> { fnOut = crcr; linkIn = rv & 1; }
      default -> fnOut = rv;
    }
    boolean useAlu = d.fn == F_ALU;
    int cin = d.cin == C1 ? 1 : d.cin == CQC ? bit(s8, 1) : 0;
    int op = useAlu ? d.aluOp : PASS, ar = useAlu ? rv : fnOut;
    // ALU
    int a = ar, b = sv;
    boolean arith = true;
    switch (op) {
      case SUBR, SUBRC -> { a = sv; b = ~ar & 0xFFFF; }
      case SUBS, SUBSC -> { a = ar; b = ~sv & 0xFFFF; }
      case ADD, ADDC -> { }
      default -> arith = false;
    }
    int sum = a + b + cin;
    int y = switch (op) {
      case AND -> ar & sv;
      case NAND -> ~(ar & sv) & 0xFFFF;
      case EXOR -> ar ^ sv;
      case NOR -> ~(ar | sv) & 0xFFFF;
      case OR -> ar | sv;
      case EXNOR -> ~(ar ^ sv) & 0xFFFF;
      case PASS -> ar;
      default -> arith ? sum & 0xFFFF : 0;
    };
    int cOut = byt ? bit(sum, 8) ^ bit(a, 8) ^ bit(b, 8) : bit(sum, 16);
    int cMsb = byt ? bit(sum, 7) ^ bit(a, 7) ^ bit(b, 7) : bit(sum, 15) ^ bit(a, 15) ^ bit(b, 15);
    int fc = arith ? cOut : 0, fovr = arith ? cOut ^ cMsb : 0;
    int fneg = byt ? bit(y, 7) : bit(y, 15);
    int fz = (byt ? (y & 0xFF) == 0 : y == 0) ? 1 : 0;
    // test logic
    int sel = d.test && ienN == 0 && !phase2 ? instr >> 1 & 15 : (int) (oet != 0 ? s8 & 15 : tin);
    int z = bit(s8, 0), c = bit(s8, 1), ng = bit(s8, 2), ov = bit(s8, 3);
    int ct = switch (sel) {
      case 0 -> ng ^ ov | z;
      case 1 -> ng ^ ov;
      case 2 -> z;
      case 3 -> ov;
      case 5 -> c;
      case 6 -> z | c ^ 1;
      case 7 -> ng;
      case 8 -> bit(s8, 4);
      case 9 -> bit(s8, 5);
      case 10 -> bit(s8, 6);
      case 11 -> bit(s8, 7);
      default -> 0;
    };
    if (edge) {
      if (phase2) r[PHASE2] = 0;
      else if (d.imm && ienN == 0) {
        r[HELD] = i;
        r[PHASE2] = 1;
      }
      if (commit && d.wrRam) ram[addr] = byt ? ramQ & 0xFF00 | y & 0xFF : y;
      if (commit && d.wrAcc) r[ACC] = byt ? accQ & 0xFF00 | y & 0xFF : y;
      if (commit && sreN == 0) {
        int nx = s8;
        if (d.ldFlags) nx = nx & 0xF0 | fovr << 3 | fneg << 2 | fc << 1 | (fz != 0 && !d.zZero ? 1 : 0);
        if (d.ldLink) nx = nx & ~0x10 | linkIn << 4;
        nx = (nx | d.stSet) & ~d.stClr & 0xFF;
        if (d.wrSt) nx = byt ? nx & 0xF0 | y & 0x0F : y & 0xFF;
        r[ST] = nx;
      }
    }
    return new int[] {s8 & 15, y, ct};
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    boolean own = in[4] == 0, dle = in[3] != 0;
    int dq = (int) (dle && !own ? in[8] : s.r[DHELD]);
    int[] o = core(rise(in, prev, 6), (int) in[0], in[1], in[2], in[5], in[7], dq, s);
    if (rise(in, prev, 6)) {
      if (dle) s.r[DHELD] = own ? o[1] : in[8];
      dq = (int) (dle && !own ? in[8] : s.r[DHELD]);
      o = core(false, (int) in[0], in[1], in[2], in[5], in[7], dq, s);
    }
    out[0] = o[0];
    out[1] = o[1];
    out[2] = o[2];
  }
}
