package vbpqa.interactionprofile;

import com.google.gson.GsonBuilder;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.level.Level;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

@EventBusSubscriber(modid = "vbpqa")
@GameTestHolder("vbpqa")
@PrefixGameTestTemplate(false)
public final class ProfileTests {
    private static void write(String name, Object data) {
        try {
            var writer = new GsonBuilder().disableHtmlEscaping().create();
            Files.writeString(Path.of("vbpqa-" + name + ".json"), writer.toJson(data) + "\n");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static int descriptors() {
        var types = Descriptors.collect();
        write("descriptors", types);
        return types.size();
    }

    private static int recipes(Level level) {
        var selections = Selections.collect(level);
        write("selection", selections);
        return selections.size();
    }

    @GameTest(template = "arena", batch = "interaction_types")
    public static void allInteractionDescriptors(GameTestHelper test) {
        test.assertTrue(descriptors() == 1606, "Unexpected block set or wood type count");
        test.succeed();
    }

    @GameTest(template = "arena", batch = "recipe_selection")
    public static void allRecipeSelections(GameTestHelper test) {
        test.assertTrue(recipes(test.getLevel()) == 7559, "Unexpected alternative input count");
        test.succeed();
    }

    @SubscribeEvent
    public static void onStart(ServerStartedEvent event) {
        if (Boolean.getBoolean("vbpqa.profiles")) {
            descriptors();
            recipes(event.getServer().overworld());
        }
    }
}
