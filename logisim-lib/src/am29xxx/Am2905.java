package am29xxx;

import java.util.Arrays;

/**
 * Am2905 quad bus transceiver (rtl/am2905*.v), and through subclasses the Am2906, Am2907, the
 * three-state Am2915A, Am2916A and Am2917A, and their _CLK parts. The receiver latches follow the
 * bus while RLE is LOW (on every evaluation); the _CLK parts load them on DRCP's rising edge.
 */
public class Am2905 extends Chip {
  final String part;
  final boolean clocked;
  final boolean tri;

  public Am2905() {
    this("2905", false);
  }

  protected Am2905(String part, boolean clocked) {
    super("Am" + part + (clocked ? "_CLK" : ""), pins(part));
    this.tri = part.startsWith("291");
    this.part = part.replace("291", "290");          // the open-collector part it follows
    this.clocked = clocked;
  }

  static String pins(String part) {
    boolean tri = part.startsWith("291");
    part = part.replace("291", "290");
    String in = "DRCP" + (part.equals("2907") ? " A:4" : " S A:4 B:4") + " BE_n RLE_n"
        + (part.equals("2906") ? "" : " OE_n") + " BUS_in:4";
    String out = (tri ? "BUS_out:4 BUS_oe" : "BUS_low:4") + " R:4" + (part.equals("2906") ? "" : " R_oe")
        + (part.equals("2905") ? "" : " ODD");
    return in + " | " + out;
  }

  @Override
  protected ChipState newState() {
    return new ChipState(2);                          // D (driver register), Q (receiver)
  }

  int pin(String n) {
    return Arrays.asList(names).indexOf(n);
  }

  static long xnor4(long x) {
    return 1 - Long.bitCount(x & 0xF) % 2;
  }

  /** The bus as the receiver sees it, given BE, the driver register and the pins. */
  long bus(long be, long d, long busIn) {
    if (tri) return be == 0 ? ~d & 0xF : busIn;
    return busIn & ~(be != 0 ? 0 : d) & 0xF;
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] g = s.r;
    boolean p2907 = part.equals("2907");
    long sel = p2907 || in[pin("S")] == 0 ? in[pin("A")] : in[pin("B")];
    long be = in[pin("BE_n")], rle = in[pin("RLE_n")], busIn = in[pin("BUS_in")];
    if (rise(in, prev, 0)) {
      if (clocked && rle == 0) g[1] = bus(be, g[0], busIn);
      g[0] = sel;
    }
    if (!clocked && rle == 0) g[1] = bus(be, g[0], busIn);
    int o = 0;
    if (tri) {
      out[o++] = ~g[0] & 0xF;
      out[o++] = be == 0 ? 1 : 0;
    } else {
      out[o++] = be != 0 ? 0 : g[0];
    }
    out[o++] = ~g[1] & 0xF;
    if (!part.equals("2906")) out[o++] = in[pin("OE_n")] == 0 ? 1 : 0;
    if (!part.equals("2905")) out[o] = xnor4(be != 0 ? g[1] : sel);
  }
}
