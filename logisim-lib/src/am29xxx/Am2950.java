package am29xxx;

import java.util.Arrays;

/**
 * Am2950 eight-bit bidirectional I/O port with handshake (rtl/am2950*.v), and through subclasses
 * the Am2951, Am2952, Am2953, Am2950_CLK and Am2951_CLK. R loads from the A bus and drives B; S
 * loads from B and drives A, each seeing the chip's own drive. The flags set on their register's
 * load and clear on a rising CLR edge (_CLK: at the CLK edge where CLR is first seen HIGH).
 */
public class Am2950 extends Chip {
  final boolean flags;
  final boolean clocked;
  final long inv;

  public Am2950() {
    this("2950", false);
  }

  protected Am2950(String part, boolean clocked) {
    super("Am" + part + (clocked ? "_CLK" : ""), pins(part, clocked));
    this.flags = part.equals("2950") || part.equals("2951");
    this.inv = part.equals("2951") || part.equals("2953") ? 0xFF : 0;
    this.clocked = clocked;
  }

  static String pins(String part, boolean clocked) {
    boolean flags = part.equals("2950") || part.equals("2951");
    return (clocked ? "CLK" : "CPR CPS") + " CER_n CES_n" + (flags ? " CLRR CLRS" : "")
        + " OEBR_n OEAS_n A_in:8 B_in:8 | A_out:8 A_oe B_out:8 B_oe" + (flags ? " FR FS" : "");
  }

  @Override
  protected ChipState newState() {
    return new ChipState(6);                          // R, S, FR, FS, CLRR and CLRS at the last CLK
  }

  int pin(String n) {
    return Arrays.asList(names).indexOf(n);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    long[] g = s.r;
    boolean aoe = in[pin("OEAS_n")] == 0, boe = in[pin("OEBR_n")] == 0;
    long a = aoe ? g[1] ^ inv : in[pin("A_in")];
    long b = boe ? g[0] ^ inv : in[pin("B_in")];
    boolean cer = in[pin("CER_n")] == 0, ces = in[pin("CES_n")] == 0;
    boolean ldr, lds, clrr = false, clrs = false;
    if (clocked) {
      boolean edge = rise(in, prev, pin("CLK"));
      ldr = edge && cer;
      lds = edge && ces;
      if (edge && flags) {
        long r = in[pin("CLRR")], q = in[pin("CLRS")];
        clrr = r != 0 && g[4] == 0;
        clrs = q != 0 && g[5] == 0;
        g[4] = r;
        g[5] = q;
      }
    } else {
      ldr = cer && rise(in, prev, pin("CPR"));
      lds = ces && rise(in, prev, pin("CPS"));
      if (flags) {
        clrr = rise(in, prev, pin("CLRR"));
        clrs = rise(in, prev, pin("CLRS"));
      }
    }
    if (ldr) {
      g[0] = a;
      g[2] = 1;
    }
    if (lds) {
      g[1] = b;
      g[3] = 1;
    }
    if (clrr) g[2] = 0;
    if (clrs) g[3] = 0;
    out[0] = g[1] ^ inv;
    out[1] = aoe ? 1 : 0;
    out[2] = g[0] ^ inv;
    out[3] = boe ? 1 : 0;
    if (flags) {
      out[4] = g[2];
      out[5] = g[3];
    }
  }
}
