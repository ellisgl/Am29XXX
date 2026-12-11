package am29xxx;

/** Am29517: the Am29516 on one clock with enables ENX, ENY, ENP (rtl/am29517.v). */
public class Am29517 extends Am29516 {
  public Am29517() {
    super("Am29517", "CLK ENX_n ENY_n ENP_n");
  }

  @Override
  protected boolean[] loads(long[] in, long[] prev) {
    boolean c = rise(in, prev, 0);
    return new boolean[] {c && in[1] == 0, c && in[2] == 0, c && in[3] == 0, c && in[3] == 0};
  }
}
