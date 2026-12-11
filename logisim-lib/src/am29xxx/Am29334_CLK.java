package am29xxx;

/** Am29334 with a clocked RAM and clocked output registers (Am29334_CLK/rtl). */
public class Am29334_CLK extends Am29334 {
  public Am29334_CLK() {
    super("Am29334_CLK", "CLK " + PINS);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    if (rise(in, prev, 0)) {
      long qa = read(in, 1, s, 0, true), qb = read(in, 1, s, 1, true);
      write(in, 1, s);
      if (in[13] != 0) s.r[0] = qa;
      if (in[14] != 0) s.r[1] = qb;
    }
    out[0] = s.r[0];
    out[1] = in[15] ^ 1;
    out[2] = s.r[1];
    out[3] = in[16] ^ 1;
  }
}
