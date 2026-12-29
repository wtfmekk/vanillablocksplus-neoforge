import net.fabricmc.api.EnvType;
import net.fabricmc.loader.impl.game.minecraft.Hooks;
import net.fabricmc.loader.impl.launch.knot.Knot;

import javax.tools.ToolProvider;
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

/** Standalone Fabric registry bootstrap. Does not call a game or server main. */
public final class Probe {
    private static Path compile(Path source) throws Exception {
        // Fabric Loader has now verified, unpacked and remapped the official server bundle.
        List<String> jars = new ArrayList<>();
        for (String root : List.of("libraries", ".fabric/remappedJars", ".fabric/processedMods")) {
            try (Stream<Path> paths = Files.walk(Path.of(root))) {
                paths.filter(path -> path.toString().endsWith(".jar"))
                        .map(Path::toString).sorted().forEach(jars::add);
            }
        }
        Path observer = Files.createDirectories(Path.of("../observer")).toRealPath();
        int code = ToolProvider.getSystemJavaCompiler().run(null, System.out, System.err, "--release", "21",
                "-proc:none", "-classpath", String.join(File.pathSeparator, jars),
                "-d", observer.toString(), source.toString());
        if (code != 0) throw new IllegalStateException("Fabric observer javac exit " + code);
        return observer;
    }

    public static void main(String[] args) {
        try {
            Knot launcher = new Knot(EnvType.SERVER);
            ClassLoader game = launcher.init(new String[0]);
            launcher.addToClassPath(compile(Path.of(args[0])));
            game.loadClass("net.minecraft.class_155").getMethod("method_36208").invoke(null); // SharedConstants.createGameVersion
            game.loadClass("net.minecraft.class_2966").getMethod("method_12851").invoke(null); // Bootstrap.initialize
            Hooks.startServer(new File("."), null); // Fabric main and server mod entrypoints
            // Mirror fabric-registry-sync-v0 5.1.2 MainMixin.afterModInit, in that order.
            // Bootstrap.initialize alone defers registry freeze until after the mod entrypoints.
            game.loadClass("net.minecraft.class_7923").getMethod("method_47476").invoke(null); // Registries.bootstrap
            game.loadClass("net.fabricmc.fabric.impl.registry.sync.trackers.vanilla.BlockInitTracker")
                    .getMethod("postFreeze").invoke(null);
            game.loadClass("net.minecraft.class_7706").getMethod("method_47334").invoke(null); // ItemGroups.collect
            // ReloadableServerResources.updateRegistryTags ends with this vanilla global cache rebuild.
            // It initializes the cached fluid and random-tick flags of blocks added by mods.
            game.loadClass("net.minecraft.class_2246").getMethod("method_26979").invoke(null);
            game.loadClass("audit.FabricSample").getMethod("export").invoke(null);
        } catch (Throwable failure) {
            failure.printStackTrace();
            System.exit(1);
        }
        System.exit(0);
    }
}
