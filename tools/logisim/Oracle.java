// Geometry oracle for the Logisim Evolution circuit generator (circ.py).
// Reads queries from stdin, one per line:  LIB<TAB>NAME<TAB>attr=val<TAB>attr=val...
// (LIB is a built-in library such as #Gates, or a jar library jar#PATH#CLASS)
// and prints one line per query: the component's bounds and its ports
// (connection points relative to the component's location, direction, width):
//   x y w h | px,py,io,width | px,py,io,width ...     (io: i, o or b)
// Run with the Logisim Evolution jar on the class path:
//   java -Djava.awt.headless=true -cp logisim-evolution.jar Oracle.java
import com.cburch.logisim.comp.EndData;
import com.cburch.logisim.data.Attribute;
import com.cburch.logisim.data.Location;
import com.cburch.logisim.tools.AddTool;
import com.cburch.logisim.tools.Library;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.HashMap;
import java.util.Map;

public class Oracle {
  @SuppressWarnings({"unchecked", "rawtypes"})
  public static void main(String[] args) throws Exception {
    Map<String, Library> libs = new HashMap<>();
    libs.put("#Wiring", new com.cburch.logisim.std.wiring.WiringLibrary());
    libs.put("#Gates", new com.cburch.logisim.std.gates.GatesLibrary());
    libs.put("#Plexers", new com.cburch.logisim.std.plexers.PlexersLibrary());
    libs.put("#Arithmetic", new com.cburch.logisim.std.arith.ArithmeticLibrary());
    libs.put("#Memory", new com.cburch.logisim.std.memory.MemoryLibrary());
    BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
    String line;
    while ((line = in.readLine()) != null) {
      if (line.isBlank()) continue;
      String[] f = line.split("\t");
      try {
        if (!libs.containsKey(f[0]) && f[0].startsWith("jar#")) {
          String[] j = f[0].split("#");
          var loader = new java.net.URLClassLoader(
              new java.net.URL[] {new java.io.File(j[1]).toURI().toURL()},
              Oracle.class.getClassLoader());
          libs.put(f[0], (Library) loader.loadClass(j[2]).getDeclaredConstructor().newInstance());
        }
        AddTool tool = (AddTool) libs.get(f[0]).getTool(f[1]);
        var factory = tool.getFactory();
        var attrs = factory.createAttributeSet();
        for (int i = 2; i < f.length; i++) {
          int eq = f[i].indexOf('=');
          String name = f[i].substring(0, eq), val = f[i].substring(eq + 1);
          Attribute a = null;
          for (Attribute<?> c : attrs.getAttributes()) if (c.getName().equals(name)) a = c;
          if (a == null) throw new IllegalArgumentException("no attribute " + name);
          attrs.setValue(a, a.parse(val));
        }
        var comp = factory.createComponent(Location.create(0, 0, false), attrs);
        var b = comp.getBounds();
        StringBuilder sb = new StringBuilder();
        sb.append(b.getX()).append(' ').append(b.getY()).append(' ')
          .append(b.getWidth()).append(' ').append(b.getHeight());
        for (EndData e : comp.getEnds()) {
          Location l = e.getLocation();
          String io = e.isInput() && e.isOutput() ? "b" : e.isInput() ? "i" : "o";
          sb.append(" | ").append(l.getX()).append(',').append(l.getY()).append(',')
            .append(io).append(',').append(e.getWidth().getWidth());
        }
        System.out.println(sb);
      } catch (Exception ex) {
        System.out.println("ERROR " + ex);
      }
      System.out.flush();
    }
  }
}
