package am29xxx;

/** A chip's storage: registers r[] and memories m[][], all held as longs. */
public final class ChipState {
  public final long[] r;
  public final long[][] m;

  public ChipState(int regs, int... memSizes) {
    r = new long[regs];
    m = new long[memSizes.length][];
    for (int i = 0; i < memSizes.length; i++) m[i] = new long[memSizes[i]];
  }

  private ChipState(long[] r, long[][] m) {
    this.r = r;
    this.m = m;
  }

  ChipState copy() {
    long[][] mm = new long[m.length][];
    for (int i = 0; i < m.length; i++) mm[i] = m[i].clone();
    return new ChipState(r.clone(), mm);
  }
}
