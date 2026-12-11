package am29xxx;

/** Am29114_CLK: the Am29114 with its interrupt latches as a register (rtl/am29114_clk*.v). */
public class Am29114_CLK extends Am29114 {
  public Am29114_CLK() {
    super("Am29114_CLK");
  }

  @Override
  protected boolean levelLatches() {
    return false;
  }
}
