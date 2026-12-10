// Runs a Logisim Evolution test vector on one circuit, without a GUI.
//   java -Djava.awt.headless=true -cp logisim-evolution.jar RunTests.java FILE.circ CIRCUIT VECTOR.txt
// Prints Logisim's report for each failing row and a pass/fail summary;
// the exit status is the number of failing rows (capped at 100), or 101 on
// an error.
import com.cburch.logisim.gui.test.TestThread;
import com.cburch.logisim.proj.ProjectActions;
import java.io.File;

public class RunTests {
  public static void main(String[] args) {
    try {
      // Load a temporary copy: Logisim may write an autosave file beside it.
      var tmp = java.nio.file.Files.createTempDirectory("logisim");
      var copy = tmp.resolve(new File(args[0]).getName());
      java.nio.file.Files.copy(new File(args[0]).toPath(), copy);
      var proj = ProjectActions.doOpenNoWindow(null, copy.toFile());
      var circuit = proj.getLogisimFile().getCircuit(args[1]);
      if (circuit == null) {
        System.err.println("no circuit " + args[1]);
        System.exit(101);
      }
      int failed = TestThread.doTestVector(proj, circuit, args[2]);
      System.exit(failed < 0 ? 101 : Math.min(failed, 100));
    } catch (Throwable e) {
      e.printStackTrace();
      System.exit(101);
    }
  }
}
