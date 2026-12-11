package am29xxx;

/** Am2964 with clocked latches and refresh counter (Am2964_CLK/rtl). */
public class Am2964_CLK extends Am2964 {
  public Am2964_CLK() {
    super("Am2964_CLK", "CLK " + PINS);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long lat = in[3] != 0 ? in[2] << 16 | in[1] : s.r[0];
    if (rise(in, prev, 0)) {
      s.r[0] = lat;
      long rfc = rfc(in, 1);
      if (in[8] == 0) s.r[1] = 0;
      else if (rfc != 0 && s.r[2] == 0) s.r[1] = (s.r[1] + 1) & 0xFF;
      s.r[2] = rfc;
    }
    core(in, 1, in[3] != 0 ? in[2] << 16 | in[1] : s.r[0], s.r[1], out);
  }
}
