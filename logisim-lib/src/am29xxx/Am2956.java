package am29xxx;

/**
 * Am2956 octal latch with three-state outputs (rtl/am2956*.v), and through subclasses the
 * inverting Am2957 and the _CLK parts. The latches follow D while G is HIGH (on every
 * evaluation); the _CLK parts load D at CLK's rising edge while G is HIGH.
 */
public class Am2956 extends Chip {
  final long inv;
  final boolean clocked;

  public Am2956() {
    this("2956", false);
  }

  protected Am2956(String part, boolean clocked) {
    super("Am" + part + (clocked ? "_CLK" : ""), (clocked ? "CLK " : "") + "G OE_n D:8 | Y:8 Y_oe");
    inv = part.equals("2957") ? 0xFF : 0;
    this.clocked = clocked;
  }

  @Override
  protected ChipState newState() {
    return new ChipState(1);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    int b = clocked ? 1 : 0;
    boolean load = clocked ? rise(in, prev, 0) && in[1] != 0 : in[0] != 0;
    if (load) s.r[0] = in[b + 2];
    out[0] = s.r[0] ^ inv;
    out[1] = in[b + 1] == 0 ? 1 : 0;
  }
}
