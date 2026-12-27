package factory.mod_@ID@;

import net.minecraft.core.Holder;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.*;
import net.minecraft.world.entity.ai.attributes.*;
import net.minecraft.world.item.*;

final class FactorySmokeGear {
    private static ItemStack stack(String id) {
        return BuiltInRegistries.ITEM.get(ResourceLocation.parse(id)).getDefaultInstance();
    }
    private static double delta(ItemStack stack, EquipmentSlot slot, Holder<Attribute> key) {
        double[] sum = {0};
        stack.forEachModifier(slot, (attr, mod) -> { if (attr.equals(key)) sum[0]+=mod.amount(); });
        return sum[0];
    }
    private static boolean near(double a, double b) { return Math.abs(a-b)<0.0001; }
    static void weapon(GameTestHelper test, String id, boolean axe, int durability,
                       double damage, double speed, double reach) {
        var s = stack(id);
        var slot = EquipmentSlot.MAINHAND;
        test.assertTrue((axe ? s.getItem() instanceof AxeItem : s.getItem() instanceof SwordItem)
            && s.getMaxDamage()==durability && s.getMaxStackSize()==1
            && near(1+delta(s,slot,Attributes.ATTACK_DAMAGE),damage)
            && near(4+delta(s,slot,Attributes.ATTACK_SPEED),speed)
            && near(3+delta(s,slot,Attributes.ENTITY_INTERACTION_RANGE),reach),id+" weapon attributes");
    }
    static void armor(GameTestHelper test, String id, String slotName, int durability,
                      int defense, double toughness, double resistance) {
        var s = stack(id);
        var slot = EquipmentSlot.valueOf(slotName);
        test.assertTrue(s.getItem() instanceof ArmorItem item && item.getEquipmentSlot()==slot
            && s.getMaxDamage()==durability && s.getMaxStackSize()==1
            && near(delta(s,slot,Attributes.ARMOR),defense)
            && near(delta(s,slot,Attributes.ARMOR_TOUGHNESS),toughness)
            && near(delta(s,slot,Attributes.KNOCKBACK_RESISTANCE),resistance), id+" armor attributes");
    }
    static void mob(GameTestHelper test, String id, double hp, double speed, double damage, double defense) {
        var key = ResourceLocation.parse(id);
        var type = BuiltInRegistries.ENTITY_TYPE.get(key);
        var egg = stack(id);
        test.assertTrue(egg.getItem() instanceof SpawnEggItem item && item.getType(egg)==type,id+" spawn egg");
        var entity = (Mob)type.create(test.getLevel());
        test.assertTrue(entity!=null && entity.getType()==type && near(entity.getMaxHealth(),hp)
            && near(entity.getAttributeBaseValue(Attributes.MOVEMENT_SPEED),speed)
            && near(entity.getAttributeBaseValue(Attributes.ARMOR),defense)
            && (damage==0 || near(entity.getAttributeBaseValue(Attributes.ATTACK_DAMAGE),damage)),id+" mob attributes");
        entity.discard();
    }
}
