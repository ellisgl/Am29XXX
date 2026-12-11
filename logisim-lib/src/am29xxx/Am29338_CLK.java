package am29xxx;

/** Am29338 with one clock and a clocked RAM (Am29338_CLK/rtl). */
public class Am29338_CLK extends Am29338 {
  public Am29338_CLK() {
    super("Am29338_CLK", "CLK QEN_n DQEN_n RESET_n RXMIT_n D:32 PD:4 BQ:2 BSW:2 BDQ:4 POS:2 OE_n"
        + OUTS);
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    if (rise(in, prev, 0)) {
      boolean reset = in[3] == 0, dclr = reset || in[4] == 0;
      long d = in[5], pd = in[6], bq = in[7], bsw = in[8], bdq = in[9];
      if (in[1] == 0 && !reset) write(s, d, pd, bq, bsw);
      if (reset) {
        s.r[QR] = s.r[QC] = 0;
        for (int i = 0; i < 4; i++) s.r[QCNT + i] = 0;
      } else if (in[1] == 0) queue(s, bq);
      if (dclr) {
        s.r[DR] = s.r[DC] = 0;
        s.r[DOFF] = in[10];
        for (int i = 0; i < 4; i++) s.r[DCNT + i] = 0;
      } else if (in[2] == 0) dequeue(s, bdq);
    }
    outputs(in, 5, s, out);
  }
}
