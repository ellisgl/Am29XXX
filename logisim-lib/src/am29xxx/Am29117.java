package am29xxx;

/** Am29117: the Am29116 with a separate D input bus and Y output enable (rtl/am29117*.v). */
public class Am29117 extends Am29116 {
  public Am29117() {
    super("Am29117", "I:16 IEN_n SRE_n DLE OEy_n OEt CP D:16 Tin:4 | Tout:4 Yout:16 Y_oe CT");
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    boolean dle = in[3] != 0, edge = rise(in, prev, 6);
    int dq = (int) (dle ? in[7] : s.r[DHELD]);
    int[] o = core(edge, (int) in[0], in[1], in[2], in[5], in[8], dq, s);
    if (edge) {
      if (dle) s.r[DHELD] = in[7];
      o = core(false, (int) in[0], in[1], in[2], in[5], in[8], dq, s);
    }
    out[0] = o[0];
    out[1] = o[1];
    out[2] = in[4] ^ 1;
    out[3] = o[2];
  }
}
