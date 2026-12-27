package factory.mod_@ID@;

import java.util.Map;
import java.util.function.Supplier;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.EquipmentSlotGroup;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.item.*;
import net.minecraft.world.item.component.ItemAttributeModifiers;
import net.neoforged.neoforge.common.SimpleTier;
import net.neoforged.neoforge.registries.DeferredRegister;

final class FactoryGear {
    static final DeferredRegister<ArmorMaterial> MATERIALS =
        DeferredRegister.create(Registries.ARMOR_MATERIAL, FactoryMod.ID);

    static Item weapon(boolean axe, Tier material, int durability, double damage, double speed, double reach, FactorySkill skill, FactoryCombo combo) {
        var tier = new SimpleTier(material.getIncorrectBlocksForDrops(), durability,
            material.getSpeed(), material.getAttackDamageBonus(), material.getEnchantmentValue(),
            material::getRepairIngredient);
        var op = AttributeModifier.Operation.ADD_VALUE;
        var hand = EquipmentSlotGroup.MAINHAND;
        var modifiers = ItemAttributeModifiers.builder()
            .add(Attributes.ATTACK_DAMAGE, new AttributeModifier(Item.BASE_ATTACK_DAMAGE_ID, damage-1, op), hand)
            .add(Attributes.ATTACK_SPEED, new AttributeModifier(Item.BASE_ATTACK_SPEED_ID, speed-4, op), hand)
            .add(Attributes.ENTITY_INTERACTION_RANGE, new AttributeModifier(
                ResourceLocation.fromNamespaceAndPath(FactoryMod.ID, "weapon_reach"), reach-3, op), hand)
            .build();
        var props = new Item.Properties().attributes(modifiers);
        if (combo!=null) return combo.create(axe,tier,props,skill);
        if (skill!=null) return skill.make(axe,tier,props);
        return axe ? new AxeItem(tier, props) : new SwordItem(tier, props);
    }

    static Supplier<ArmorItem> armor(String name, ArmorItem.Type slot, Holder<ArmorMaterial> material,
            int durability, int defense, float toughness, float resistance) {
        var holder = MATERIALS.register(name, () -> {
            var base = material.value();
            return new ArmorMaterial(Map.of(slot, defense), base.enchantmentValue(), base.equipSound(),
                base.repairIngredient(), base.layers(), toughness, resistance);
        });
        return () -> new ArmorItem(holder,slot,new Item.Properties().durability(durability));
    }
}
