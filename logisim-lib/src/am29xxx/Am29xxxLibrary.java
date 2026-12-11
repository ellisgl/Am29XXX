package am29xxx;

import com.cburch.logisim.tools.AddTool;
import com.cburch.logisim.tools.Library;
import com.cburch.logisim.tools.Tool;
import java.util.ArrayList;
import java.util.List;

/**
 * The Am29xx chips as Logisim Evolution components. Load the jar in Logisim
 * with Project, Load Library, JAR Library. Running the class prints each
 * chip's pins (used by test_lib.py).
 */
public class Am29xxxLibrary extends Library {
  static Chip[] chips() {
    return new Chip[] {
      new Am2901(), new Am2902(), new Am2904(), new Am2914(), new Am2914_CLK(), new Am29114(), new Am29114_CLK(), new Am2922(), new Am29818(), new Am29705(), new Am29705_CLK(), new Am29516(), new Am29517(), new Am29501(), new Am29540(), new Am29540_CLK(), new Am29520(), new Am29521(), new Am2968(), new Am2968_CLK(), new Am2905(), new Am2906(), new Am2907(), new Am2905_CLK(), new Am2906_CLK(), new Am2907_CLK(), new Am2915(), new Am2916(), new Am2917(), new Am2915_CLK(), new Am2916_CLK(), new Am2917_CLK(), new Am2918(), new Am2920(), new Am2921(), new Am2950(), new Am2951(), new Am2952(), new Am2953(), new Am2950_CLK(), new Am2951_CLK(), new Am2954(), new Am2955(), new Am2956(), new Am2957(), new Am2956_CLK(), new Am2957_CLK(), new Am2958(), new Am2909(), new Am2911(), new Am2910(), new Am29337(), new Am2930(), new Am2932(), new Am2940(), new Am2942(), new Am29101(), new Am2903(), new Am29203(), new Am29334(), new Am29334_CLK(), new Am2964(), new Am2964_CLK(), new Am2960(), new Am2960_CLK(), new Am29C660(), new Am29C660_CLK(), new Am29338(), new Am29338_CLK(), new Am29323(), new Am29116(), new Am29117(), new Am29112(), new Am29331(), new Am29332(), new Am29325(), new Am29327(),
    };
  }

  private final List<Tool> tools = new ArrayList<>();

  public Am29xxxLibrary() {
    for (Chip c : chips()) tools.add(new AddTool(c));
  }

  @Override
  public String getName() {
    return "Am29XXX";
  }

  @Override
  public String getDisplayName() {
    return "Am29XXX chips";
  }

  @Override
  public List<? extends Tool> getTools() {
    return tools;
  }

  public static void main(String[] args) {
    for (Chip c : chips()) {
      StringBuilder sb = new StringBuilder(c.getName()).append('\t');
      for (int i = 0; i < c.names.length; i++) {
        if (i == c.nIn) sb.append("| ");
        sb.append(c.names[i]).append(':').append(c.widths[i]).append(' ');
      }
      System.out.println(sb.toString().trim());
    }
  }
}
