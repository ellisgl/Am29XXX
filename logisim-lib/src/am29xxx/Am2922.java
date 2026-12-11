package am29xxx;

/** Am2922 eight-input multiplexer with control register (rtl/am2922*.v). */
public class Am2922 extends Chip {
  public Am2922() {
    super("Am2922", "CP D:8 A B C POL RE_n CLR_n ME_n OE_n | Y Y_oe");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(1);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] r = s.r;
    if (in[7] == 0) r[0] = 0;                         // asynchronous clear
    else if (rise(in, prev, 0) && in[6] == 0) r[0] = in[5] << 3 | in[4] << 2 | in[3] << 1 | in[2];
    long m = in[8] != 0 ? 0 : in[1] >> (r[0] & 7) & 1;
    out[0] = (r[0] >> 3) != 0 ? m : 1 - m;
    out[1] = 1 - in[9];
  }
}
