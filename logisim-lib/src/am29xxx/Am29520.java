package am29xxx;

/** Am29520 multilevel pipeline register (rtl/am29520*.v); Am29521 overrides the loads. */
public class Am29520 extends Chip {
  public Am29520() {
    this("Am29520");
  }

  protected Am29520(String name) {
    super(name, "CLK I:2 D:8 S:2 OE_n | Y:8 Y_oe");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(4);                          // A1 A2 B1 B2
  }

  /** I = 1 and I = 2 push the first level down (Am29520) or overwrite it (Am29521). */
  protected boolean pushes() {
    return true;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] g = s.r;
    if (rise(in, prev, 0)) {
      long d = in[2];
      switch ((int) in[1]) {
        case 0 -> {
          g[3] = g[2];
          g[2] = g[1];
          g[1] = g[0];
          g[0] = d;
        }
        case 1 -> {
          if (pushes()) g[3] = g[2];
          g[2] = d;
        }
        case 2 -> {
          if (pushes()) g[1] = g[0];
          g[0] = d;
        }
        default -> { }
      }
    }
    out[0] = g[3 - (int) in[3]];
    out[1] = in[4] == 0 ? 1 : 0;
  }
}
