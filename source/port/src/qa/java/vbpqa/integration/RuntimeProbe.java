package vbpqa.integration;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.MinecraftServer;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.OnDatapackSyncEvent;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

@EventBusSubscriber(modid = "vbpqa")
@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class RuntimeProbe {
    private static final Path DIR = Path.of("vbpqa");
    private static final Gson JSON = new GsonBuilder().disableHtmlEscaping().create();
    private static int reloads;

    @SubscribeEvent
    public static void start(ServerStartedEvent event) {
        reloads = 0;
        if (Boolean.getBoolean("vbpqa.export")) observe(event.getServer(), "startup");
    }

    @SubscribeEvent
    public static void reload(OnDatapackSyncEvent event) {
        // Player joins also emit this event, with a non-null player.
        if (event.getPlayer() == null && Boolean.getBoolean("vbpqa.export")) {
            observe(event.getPlayerList().getServer(), "reload-" + ++reloads);
        }
    }

    @GameTest(template = "arena", batch = "runtime_observation", timeoutTicks = 200)
    public static void registryAndServerDataSurviveReload(GameTestHelper test) {
        var server = test.getLevel().getServer();
        var before = observe(server, "gametest");
        var previousManager = server.getRecipeManager();
        server.reloadResources(server.getPackRepository().getSelectedIds()).join();
        var after = observe(server, "gametest-reload");
        test.assertTrue(server.getRecipeManager() != previousManager, "Server recipe manager was not reloaded");
        test.assertTrue(before.equals(after), "Runtime exports changed during a reload. Compare the vbpqa snapshots");
        var registry = after.runtime;
        test.assertTrue(registry.blocks().size() == 2810 && registry.items().size() == 2820, "Unexpected registry sizes");
        test.assertTrue(registry.reverseBlockItems().size() == registry.blocks().size(), "Unexpected block item count");
        registry.blocks().forEach((id, entry) ->
                test.assertTrue(id.equals(registry.reverseBlockItems().get(entry.item())), "Block item does not map back to " + id));
        test.assertTrue(after.data.recipes().size() == 3383, "Unexpected recipe count");
        test.assertTrue(after.data.loot().size() == 2810, "Unexpected loot table count");
        test.assertTrue(after.data.advancementRewards().size() == 3383, "Unexpected advancement count");
        test.succeed();
    }

    private record Snapshot(RuntimeManifest runtime, ServerData data) {}

    private static Snapshot observe(MinecraftServer server, String phase) {
        String run = System.getProperty("vbpqa.run", "");
        if (!run.isEmpty()) {
            if (!run.matches("[a-zA-Z0-9_-]{1,48}")) throw new IllegalArgumentException("Invalid vbpqa.run");
            phase = run + "-" + phase;
        }
        var registry = RuntimeManifest.collect(server);
        var data = ServerData.collect(server);
        try {
            Files.createDirectories(DIR);
            var digests = new TreeMap<String, String>();
            save(digests, "blocks-" + phase + ".txt",
                    registry.blocks().keySet().stream().sorted().collect(Collectors.joining("\n", "", "\n")));
            save(digests, "items-" + phase + ".txt",
                    registry.items().stream().sorted().collect(Collectors.joining("\n", "", "\n")));
            save(digests, "runtime-" + phase + ".json", JSON.toJson(registry) + "\n");
            save(digests, "server_data-" + phase + ".json", JSON.toJson(data) + "\n");
            save(new TreeMap<>(), "complete-" + phase + ".json", JSON.toJson(digests) + "\n");
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
        return new Snapshot(registry, data);
    }

    private static void save(Map<String, String> digests, String name, String value) throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        try {
            digests.put(name, HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
        Path pending = DIR.resolve(name + ".tmp");
        Files.write(pending, bytes);
        Files.move(pending, DIR.resolve(name), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }
}
