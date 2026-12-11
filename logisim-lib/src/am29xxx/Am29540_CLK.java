package am29xxx;

/** Am29540_CLK: the Am29540 with its set-up latches as flip-flops (rtl/am29540_clk*.v). */
public class Am29540_CLK extends Am29540 {
  public Am29540_CLK() {
    super("Am29540_CLK");
  }

  @Override
  protected boolean levelLatches() {
    return false;
  }
}
