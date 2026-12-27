package factory.mod_@ID@;

import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

@GameTestHolder("@ID@")
@PrefixGameTestTemplate(false)
public class FactorySmoke {
    @GameTest(templateNamespace = "minecraft", template = "bastion/mobs/empty")
    public static void factoryRegistry(GameTestHelper test) {
        @ASSERTIONS@
        try {
            var names = BuiltInRegistries.ITEM.keySet().stream()
                .filter(k -> k.getNamespace().equals("minecraft"))
                .map(ResourceLocation::getPath).sorted().toList();
            java.nio.file.Files.write(java.nio.file.Path.of("factory-items.txt"), names);
        } catch (java.io.IOException ex) {
            throw new java.io.UncheckedIOException(ex);
        }
        System.out.println("FACTORY_GAME_PASS @ID@");
        test.succeed();
    }

@CHECK_METHODS@
}
