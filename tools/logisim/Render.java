// Renders every circuit of a Logisim Evolution file to PNG, without a GUI.
//   java -Djava.awt.headless=true -cp logisim-evolution.jar Render.java FILE.circ OUTDIR [SCALE]
import com.cburch.logisim.comp.ComponentDrawContext;
import com.cburch.logisim.proj.ProjectActions;
import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.io.File;
import javax.imageio.ImageIO;

public class Render {
  public static void main(String[] args) throws Exception {
    // Load a temporary copy: Logisim may write an autosave file beside it.
    var tmp = java.nio.file.Files.createTempDirectory("logisim");
    var copy = tmp.resolve(new File(args[0]).getName());
    java.nio.file.Files.copy(new File(args[0]).toPath(), copy);
    var proj = ProjectActions.doOpenNoWindow(null, copy.toFile());
    double scale = args.length > 2 ? Double.parseDouble(args[2]) : 1.0;
    new File(args[1]).mkdirs();
    for (var circuit : proj.getLogisimFile().getCircuits()) {
      var probe = new BufferedImage(1, 1, BufferedImage.TYPE_INT_RGB).getGraphics();
      var bds = circuit.getBounds(probe).expand(20);
      int w = (int) Math.round(bds.getWidth() * scale), h = (int) Math.round(bds.getHeight() * scale);
      var img = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
      var base = img.getGraphics();
      var g = (Graphics2D) base.create();
      g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
      g.setColor(Color.WHITE);
      g.fillRect(0, 0, w, h);
      g.scale(scale, scale);
      g.translate(-bds.getX(), -bds.getY());
      var state = proj.getCircuitState(circuit);
      circuit.draw(new ComponentDrawContext(null, circuit, state, base, g, true), null);
      var out = new File(args[1], circuit.getName() + ".png");
      ImageIO.write(img, "PNG", out);
      System.out.println(out + " " + w + "x" + h);
    }
    System.exit(0);
  }
}
