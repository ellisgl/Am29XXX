package am29xxx;

/** Am29521 multilevel pipeline register (rtl/am29521*.v): first-level-only loads. */
public class Am29521 extends Am29520 {
  public Am29521() {
    super("Am29521");
  }

  @Override
  protected boolean pushes() {
    return false;
  }
}
