package factory.mod_@ID@;

import java.util.*;
import java.util.function.Supplier;
import net.minecraft.core.registries.Registries;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.ai.attributes.*;
import net.minecraft.world.entity.animal.Cow;
import net.minecraft.world.entity.monster.*;
import net.minecraft.world.item.Item;
import net.neoforged.neoforge.common.DeferredSpawnEggItem;
import net.neoforged.neoforge.event.entity.EntityAttributeCreationEvent;
import net.neoforged.neoforge.registries.DeferredRegister;

final class FactoryMobs {
    static final DeferredRegister<EntityType<?>> TYPES =
        DeferredRegister.create(Registries.ENTITY_TYPE, FactoryMod.ID);
    static final Map<String,Supplier<EntityType<Zombie>>> ZOMBIES = new LinkedHashMap<>();
    static final Map<String,Supplier<EntityType<Spider>>> SPIDERS = new LinkedHashMap<>();
    static final Map<String,Supplier<EntityType<Cow>>> COWS = new LinkedHashMap<>();
    private static final List<java.util.function.Consumer<EntityAttributeCreationEvent>> ATTRS = new ArrayList<>();

    static void attributes(EntityAttributeCreationEvent event) {
        ATTRS.forEach(register -> register.accept(event));
    }

    static Supplier<DeferredSpawnEggItem> create(String id, String kind, int color,
            double health, double speed, double damage, double defense) {
        return switch (kind) {
            case "cow" -> mob(id, color, COWS, Cow::new, Cow::createAttributes,
                MobCategory.CREATURE, 0.9f, 1.4f, health, speed, damage, defense);
            case "spider" -> mob(id, color, SPIDERS, Spider::new, Spider::createAttributes,
                MobCategory.MONSTER, 1.4f, 0.9f, health, speed, damage, defense);
            case "zombie" -> mob(id, color, ZOMBIES, Zombie::new, Zombie::createAttributes,
                MobCategory.MONSTER, 0.6f, 1.95f, health, speed, damage, defense);
            default -> throw new IllegalArgumentException(kind);
        };
    }

    private static <T extends Mob> Supplier<DeferredSpawnEggItem> mob(
            String id, int color, Map<String,Supplier<EntityType<T>>> group,
            EntityType.EntityFactory<T> factory, Supplier<AttributeSupplier.Builder> base,
            MobCategory category, float width, float height, double hp, double speed, double damage, double armor) {
        Supplier<EntityType<T>> type = TYPES.register(id, () ->
            EntityType.Builder.of(factory,category).sized(width,height)
                .clientTrackingRange(10).build(FactoryMod.ID+":"+id));
        group.put(id,type);
        ATTRS.add(event -> {
            var attributes = base.get().add(Attributes.MAX_HEALTH,hp)
                .add(Attributes.MOVEMENT_SPEED,speed).add(Attributes.ARMOR,armor);
            if (category==MobCategory.MONSTER) attributes.add(Attributes.ATTACK_DAMAGE,damage);
            event.put(type.get(),attributes.build());
        });
        return () -> new DeferredSpawnEggItem(type,color,0xf9edd1,new Item.Properties());
    }
}
