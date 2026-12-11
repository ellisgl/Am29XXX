package am29xxx;

/** Am2920 octal D flip-flop with clear, clock enable and three-state control (rtl/am2920*.v). */
public class Am2920 extends Chip {
  public Am2920() {
    super("Am2920", "CP CLR_n E_n OE_n D:8 | Y:8 Y_oe");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(1);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    if (in[1] == 0) s.r[0] = 0;
    else if (rise(in, prev, 0) && in[2] == 0) s.r[0] = in[4];
    out[0] = s.r[0];
    out[1] = in[3] == 0 ? 1 : 0;
  }
}
