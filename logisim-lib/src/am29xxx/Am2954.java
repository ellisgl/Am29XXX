package am29xxx;

/** Am2954 octal register with three-state outputs (rtl/am2954*.v); Am2955 inverts. */
public class Am2954 extends Chip {
  final long inv;

  public Am2954() {
    this("2954");
  }

  protected Am2954(String part) {
    super("Am" + part, "CP OE_n D:8 | Y:8 Y_oe");
    inv = part.equals("2955") ? 0xFF : 0;
  }

  @Override
  protected ChipState newState() {
    return new ChipState(1);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    if (rise(in, prev, 0)) s.r[0] = in[2];
    out[0] = s.r[0] ^ inv;
    out[1] = in[1] == 0 ? 1 : 0;
  }
}
