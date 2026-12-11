package am29xxx;

import com.cburch.logisim.data.Bounds;
import com.cburch.logisim.data.Direction;
import com.cburch.logisim.data.Location;
import com.cburch.logisim.data.Value;
import com.cburch.logisim.instance.InstanceFactory;
import com.cburch.logisim.instance.InstancePainter;
import com.cburch.logisim.instance.InstanceState;
import com.cburch.logisim.instance.Port;
import java.awt.Color;
import java.awt.Font;
import java.awt.Graphics;
import java.util.ArrayList;
import java.util.List;

/**
 * One Am29xx chip as a Logisim component: a box with the inputs on the west
 * edge and the outputs on the east edge, in the order of the pin spec, and a
 * behavioural model in Java (no internal circuit to look into).
 *
 * <p>The pin spec is "IN IN:width ... | OUT OUT:width ...". Pin names and
 * order match the chip's generated Logisim circuit (logisim/&lt;part&gt;.circ),
 * so the same test vectors run on both. Tri-state pins are split into
 * _in / _out / _oe pins as in the RTL.
 *
 * <p>A subclass implements {@link #eval}: given the input values now and at
 * the previous evaluation (for edges), it updates its state and writes every
 * output. Inputs that are not fully defined read as 0 in their undefined bits.
 */
public abstract class Chip extends InstanceFactory {
  static final int DELAY = 1;
  final String[] names;
  final int[] widths;
  final int nIn, nOut;
  final int width, height;

  protected Chip(String name, String pins) {
    super(name);
    String[] sides = pins.split("\\|");
    List<String> n = new ArrayList<>();
    List<Integer> w = new ArrayList<>();
    int[] counts = new int[2];
    for (int s = 0; s < 2; s++) {
      for (String p : sides[s].trim().split("\\s+")) {
        if (p.isEmpty()) continue;
        int c = p.indexOf(':');
        n.add(c < 0 ? p : p.substring(0, c));
        w.add(c < 0 ? 1 : Integer.parseInt(p.substring(c + 1)));
        counts[s]++;
      }
    }
    names = n.toArray(new String[0]);
    widths = w.stream().mapToInt(Integer::intValue).toArray();
    nIn = counts[0];
    nOut = counts[1];
    int li = 0, lo = 0;
    for (int i = 0; i < names.length; i++) {
      if (i < nIn) li = Math.max(li, names[i].length());
      else lo = Math.max(lo, names[i].length());
    }
    width = Math.max(10 * ((7 * (li + lo) + 30 + 9) / 10), 10 * ((8 * name.length() + 30) / 10));
    height = 20 * (Math.max(nIn, nOut) + 1) + 10;
    Port[] ports = new Port[names.length];
    for (int i = 0; i < names.length; i++) {
      boolean in = i < nIn;
      int y = 20 * ((in ? i : i - nIn) + 1) + 10;
      ports[i] = new Port(in ? 0 : width, y, in ? Port.INPUT : Port.OUTPUT, widths[i]);
    }
    setPorts(ports);
    setOffsetBounds(Bounds.create(0, 0, width, height));
  }

  /** Number of state registers (longs) and memories this chip keeps. */
  protected abstract ChipState newState();

  /**
   * Update the state from the inputs (in) and their previous values (prev),
   * and set every output in out.
   */
  protected abstract void eval(long[] in, long[] prev, long[] out, ChipState s);

  protected static boolean rise(long[] in, long[] prev, int i) {
    return in[i] != 0 && prev[i] == 0;
  }

  protected static boolean fall(long[] in, long[] prev, int i) {
    return in[i] == 0 && prev[i] != 0;
  }

  static long read(Value v) {
    if (v.isFullyDefined()) return v.toLongValue();
    long r = 0;
    for (int b = 0; b < v.getWidth(); b++) if (v.get(b) == Value.TRUE) r |= 1L << b;
    return r;
  }

  static final class Data implements com.cburch.logisim.instance.InstanceData {
    ChipState state;
    long[] prev;

    @Override
    public Data clone() {
      Data d = new Data();
      d.state = state.copy();
      d.prev = prev.clone();
      return d;
    }
  }

  @Override
  public void propagate(InstanceState st) {
    Data d = (Data) st.getData();
    if (d == null) {
      d = new Data();
      d.state = newState();
      d.prev = new long[nIn];
      st.setData(d);
    }
    long[] in = new long[nIn];
    for (int i = 0; i < nIn; i++) {
      long m = widths[i] == 64 ? -1L : (1L << widths[i]) - 1;
      in[i] = read(st.getPortValue(i)) & m;
    }
    long[] out = new long[nOut];
    eval(in, d.prev, out, d.state);
    d.prev = in;
    for (int j = 0; j < nOut; j++)
      st.setPort(nIn + j, Value.createKnown(widths[nIn + j], out[j]), DELAY);
  }

  @Override
  public void paintInstance(InstancePainter p) {
    Graphics g = p.getGraphics();
    Location loc = p.getLocation();
    int x = loc.getX(), y = loc.getY();
    g.setColor(Color.WHITE);
    g.fillRect(x, y, width, height);
    g.setColor(Color.BLACK);
    g.drawRect(x, y, width, height);
    Font f = g.getFont();
    g.setFont(f.deriveFont(Font.BOLD, 12f));
    String t = getName();
    g.drawString(t, x + (width - g.getFontMetrics().stringWidth(t)) / 2, y + 15);
    g.setFont(f.deriveFont(10f));
    for (int i = 0; i < names.length; i++) {
      boolean in = i < nIn;
      int py = y + 20 * ((in ? i : i - nIn) + 1) + 10 + 4;
      String s = names[i];
      int sw = g.getFontMetrics().stringWidth(s);
      g.drawString(s, in ? x + 4 : x + width - 4 - sw, py);
    }
    g.setFont(f);
    p.drawPorts();
  }
}
