// Builds am29xxx.jar, the Logisim Evolution component library, from src/,
// without a separate JDK install: the compiler comes from the java runtime.
//   java -cp $LOGISIM_JAR Build.java
import java.io.File;
import java.io.FileOutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.jar.Attributes;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;
import java.util.jar.Manifest;
import java.util.stream.Stream;
import javax.tools.ToolProvider;

public class Build {
  public static void main(String[] args) throws Exception {
    Path here = Path.of(".").toAbsolutePath().normalize();
    Path classes = here.resolve("build/classes");
    if (Files.exists(classes))
      try (Stream<Path> s = Files.walk(classes)) {
        s.sorted(java.util.Comparator.reverseOrder()).map(Path::toFile).forEach(File::delete);
      }
    Files.createDirectories(classes);
    List<String> cmd = new ArrayList<>(List.of("-source", "21", "-target", "21", "-Xlint:all", "-Xlint:-serial", "-Xlint:-options", "-Xlint:-this-escape",
        "-cp", System.getProperty("java.class.path"), "-d", classes.toString()));
    try (Stream<Path> s = Files.walk(here.resolve("src"))) {
      s.filter(p -> p.toString().endsWith(".java")).forEach(p -> cmd.add(p.toString()));
    }
    int rc = ToolProvider.getSystemJavaCompiler().run(null, null, null, cmd.toArray(new String[0]));
    if (rc != 0) System.exit(rc);
    Manifest mf = new Manifest();
    mf.getMainAttributes().put(Attributes.Name.MANIFEST_VERSION, "1.0");
    mf.getMainAttributes().put(new Attributes.Name("Library-Class"), "am29xxx.Am29xxxLibrary");
    try (JarOutputStream jar = new JarOutputStream(new FileOutputStream("am29xxx.jar"), mf);
         Stream<Path> s = Files.walk(classes)) {
      for (Path p : (Iterable<Path>) s.filter(Files::isRegularFile).sorted()::iterator) {
        JarEntry e = new JarEntry(classes.relativize(p).toString().replace(File.separatorChar, '/'));
        e.setTime(0);
        jar.putNextEntry(e);
        jar.write(Files.readAllBytes(p));
        jar.closeEntry();
      }
    }
    System.out.println("wrote am29xxx.jar");
  }
}
