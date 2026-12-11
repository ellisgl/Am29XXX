package am29xxx;

/** Am2911 four-bit microprogram sequencer: the Am2909 without OR inputs, R = D. */
public class Am2911 extends Am2909 {
  public Am2911() {
    super("Am2911", "CP S:2 FE_n PUP RE_n D:4 ZERO_n OE_n CN | Y:4 Y_oe CN4");
  }

  @Override
  protected void eval(long[] in, long[] prev, long[] out, ChipState s) {
    core(rise(in, prev, 0), in[1], in[2], in[3], in[4], in[5], in[5], 0, in[6], in[7], in[8],
         out, s);
  }
}
