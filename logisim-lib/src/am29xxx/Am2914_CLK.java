package am29xxx;

/** Am2914_CLK: the Am2914 with its interrupt latches as flip-flops (rtl/am2914_clk*.v). */
public class Am2914_CLK extends Am2914 {
  public Am2914_CLK() {
    super("Am2914_CLK", "");
  }

  @Override
  protected boolean levelLatches() {
    return false;
  }
}
