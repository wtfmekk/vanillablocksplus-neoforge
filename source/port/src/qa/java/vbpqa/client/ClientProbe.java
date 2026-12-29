package vbpqa.client;

import com.google.gson.GsonBuilder;
import com.mojang.logging.LogUtils;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.FileTime;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.ModelEvent;
import net.neoforged.neoforge.common.NeoForge;

/** Opt-in companion mod. Read-only game observations, no production or expected-manifest dependencies. */
@Mod(value = "vbpqa", dist = Dist.CLIENT)
public final class ClientProbe {
    private int generation;
    private int lastGeneration = -1;
    private int sequence;
    private int poll;
    private FileTime request;
    private ClientLevel level;
    private ClientSample scan;

    public ClientProbe(IEventBus modBus) {
        if (!Boolean.getBoolean("vbpqa.client")) return;
        modBus.addListener(ModelEvent.BakingCompleted.class, event -> generation++);
        NeoForge.EVENT_BUS.addListener(ClientTickEvent.Post.class, this::tick);
    }

    private void tick(ClientTickEvent.Post event) {
        Minecraft mc = Minecraft.getInstance();
        if (level != mc.level || lastGeneration != generation) {
            level = mc.level;
            lastGeneration = generation;
            scan = null;
            request = null;
        }
        if (mc.player == null || level == null || mc.getOverlay() != null || mc.player.tickCount < 30) return;
        if (level.getChunkSource().getLoadedChunksCount() == 0) return;
        try {
            Path root = mc.gameDirectory.toPath();
            if (scan == null) {
                if (++poll % 10 != 0) return;
                Path trigger = root.resolve("vbpqa-client.request");
                FileTime stamp = Files.isRegularFile(trigger) ? Files.getLastModifiedTime(trigger) : FileTime.fromMillis(0);
                if (stamp.equals(request)) return;
                request = stamp;
                scan = new ClientSample(mc);
                LogUtils.getLogger().info("VBP QA client inspection {} started at model generation {}", ++sequence, generation);
            }
            if (scan.step()) {
                var result = scan.finish();
                result.put("modelGeneration", generation);
                result.put("sequence", sequence);
                result.put("requestMillis", request.toMillis());
                var writer = new GsonBuilder().disableHtmlEscaping().create();
                Path tmp = root.resolve("vbpqa-client.json.tmp");
                try (var out = Files.newBufferedWriter(tmp)) {
                    writer.toJson(result, out);
                    out.newLine();
                }
                Files.move(tmp, root.resolve("vbpqa-client.json"), StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
                LogUtils.getLogger().info("VBP QA client inspection {} finished", sequence);
                scan = null;
            }
        } catch (IOException failure) {
            throw new UncheckedIOException("Client observation could not be written", failure);
        }
    }
}
