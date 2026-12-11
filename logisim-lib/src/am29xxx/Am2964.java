package am29xxx;

/** Am2964 dynamic memory controller (rtl/am2964*.v). */
public class Am2964 extends Chip {
  static final String PINS = "A:16 RSEL:2 LE MSEL RFSH_n RASI_n CASI_n CLR_n TC128"
      + " | Q:8 RAS_n:4 CASO_n TC_n";

  public Am2964() {
    super("Am2964", PINS);
  }

  protected Am2964(String name, String pins) {
    super(name, pins);
  }

  @Override
  protected ChipState newState() {
    return new ChipState(3);             // address latch {bank, col, row}, counter, RFC_R
  }

  /** The core outputs from the latched address and counter; o = offset of A. */
  static void core(long[] in, int o, long lat, long cnt, long[] out) {
    long row = lat & 0xFF, col = lat >> 8 & 0xFF, bank = lat >> 16;
    long msel = in[o + 3], rfshN = in[o + 4], rasiN = in[o + 5], casiN = in[o + 6];
    long raddr = ~cnt & 0xFF;
    out[0] = rfshN == 0 ? raddr : msel != 0 ? row : col;
    out[1] = rfshN == 0 ? (rasiN != 0 ? 15 : 0) : ~((rasiN ^ 1) << bank) & 15;
    out[2] = rfshN == 0 || casiN != 0 ? 1 : 0;
    out[3] = raddr == 0 || in[o + 8] != 0 && (raddr & 0x7F) == 0 ? 0 : 1;
  }

  static long rfc(long[] in, int o) {
    return in[o + 4] | in[o + 5];
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    if (in[2] != 0) s.r[0] = in[1] << 16 | in[0];
    if (in[7] == 0) s.r[1] = 0;
    else if (rfc(in, 0) != 0 && rfc(prev, 0) == 0) s.r[1] = (s.r[1] + 1) & 0xFF;
    core(in, 0, s.r[0], s.r[1], out);
  }
}
