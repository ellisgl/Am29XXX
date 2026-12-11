package am29xxx;

/** Am2942 programmable timer/counter, DMA address generator (rtl/am2942*.v). */
public class Am2942 extends Am2940 {
  public Am2942() {
    super("Am2942", "CP I:4 IE_n D_in:8 OED_n ACI_n WCI_n | D_out:8 D_oe ACO_n WCO_n DONE_out");
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    int i = (int) in[1], op = i & 7;
    boolean tc = (i & 8) != 0, en = in[2] == 0;
    int ysel;
    if (!en) ysel = tc ? 2 : 3;
    else ysel = switch (i) {
      case 0x0, 0x6, 0xE -> 0;
      case 0x1, 0x8 -> 1;
      case 0x2, 0x5, 0xA, 0xD, 0xF -> 2;
      default -> 3;
    };
    if (rise(in, prev, 0))
      clock(s, en && op == 0, en && op == 5, en && op == 6, en && (op == 4 || tc && op == 1),
            en && (op == 4 || tc && op == 7),
            !en || (!tc ? op == 7 : op != 1 && op != 4 && op != 5),
            !en || (!tc ? op == 7 : op <= 3 || op == 5), in[3], in[5], in[6]);
    long[] o = outs(s, ysel, in[5], in[6]);
    out[0] = o[0];
    out[1] = in[4] ^ 1;
    out[2] = o[1];
    out[3] = o[2];
    out[4] = o[3];
  }
}
