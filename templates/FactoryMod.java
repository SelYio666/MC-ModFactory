package factory.mod_@ID@;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.world.food.FoodProperties;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.registries.DeferredRegister;

@Mod(FactoryMod.ID)
public final class FactoryMod {
    public static final String ID = "@ID@";
    private static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks(ID);
    private static final DeferredRegister.Items ITEMS = DeferredRegister.createItems(ID);
    private static final DeferredRegister<CreativeModeTab> TABS =
        DeferredRegister.create(Registries.CREATIVE_MODE_TAB, ID);
    private static final List<Supplier<? extends Item>> ENTRIES = new ArrayList<>();

    public FactoryMod(IEventBus bus) {
        @REGISTER@
        @EXTENSIONS@
        TABS.register("main", () -> CreativeModeTab.builder()
            .title(Component.translatable("itemGroup." + ID))
            .icon(() -> ENTRIES.getFirst().get().getDefaultInstance())
            .displayItems((params, out) -> ENTRIES.forEach(item -> out.accept(item.get())))
            .build());
        BLOCKS.register(bus);
        ITEMS.register(bus);
        TABS.register(bus);
    }

@REGISTER_METHODS@
}
