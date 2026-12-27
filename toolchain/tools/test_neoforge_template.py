import json
import tempfile
import unittest
from pathlib import Path

import neoforge_template


class NeoForgeTemplateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_generates_moddevgradle_project_and_gametest_entry(self):
        output = self.root / "sunmint"

        result = neoforge_template.create_project(
            output,
            mod_id="sunmint",
            mod_name="Sun Mint",
            group_id="local.sunmint",
            mod_version="0.1.0",
            mod_license="MIT",
        )

        self.assertEqual(result["mod_id"], "sunmint")
        self.assertEqual(result["files"], 10)
        self.assertTrue((output / "settings.gradle").is_file())
        self.assertTrue((output / "build.gradle").is_file())
        self.assertTrue((output / "gradle.properties").is_file())
        self.assertTrue((output / "src/main/java/local/sunmint/SunmintMod.java").is_file())
        self.assertTrue((output / "src/main/java/local/sunmint/SunmintGameTests.java").is_file())
        self.assertTrue((output / "src/main/templates/META-INF/neoforge.mods.toml").is_file())
        build = (output / "build.gradle").read_text(encoding="utf-8")
        self.assertIn("id 'net.neoforged.moddev' version '2.0.150'", build)
        self.assertIn('gameTestServer {', build)
        self.assertIn("exclude '**/SunmintGameTests*.class'", build)
        self.assertIn("if (project.parchment_mappings_version)", build)
        self.assertNotIn("neoforge.enabledGameTestNamespaces", build)
        self.assertNotIn("foojay", (output / "settings.gradle").read_text(encoding="utf-8"))
        props = (output / "gradle.properties").read_text(encoding="utf-8")
        self.assertIn("neo_version=21.1.268", props)
        self.assertIn("parchment_mappings_version=\n", props)
        toml = (output / "src/main/templates/META-INF/neoforge.mods.toml").read_text(encoding="utf-8")
        self.assertIn('modId="${mod_id}"', toml)
        game_test = (output / "src/main/java/local/sunmint/SunmintGameTests.java").read_text(encoding="utf-8")
        self.assertIn("@GameTestHolder(SunmintMod.MOD_ID)", game_test)
        self.assertIn("@PrefixGameTestTemplate(false)", game_test)
        self.assertIn('@GameTest(templateNamespace = "minecraft", template = "bastion/mobs/empty")', game_test)
        self.assertIn('helper.assertTrue(BuiltInRegistries.ITEM.containsKey(key)', game_test)
        self.assertIn('helper.assertTrue(stack.getMaxStackSize() == 16', game_test)
        self.assertIn('FACTORY_GAME_PASS sunmint', game_test)
        mod = (output / "src/main/java/local/sunmint/SunmintMod.java").read_text(encoding="utf-8")
        self.assertIn('ITEMS.registerSimpleItem("starter_token", new Item.Properties().stacksTo(16))', mod)
        self.assertIn('ITEMS.register(modEventBus)', mod)
        model = output / "src/main/resources/assets/sunmint/models/item/starter_token.json"
        self.assertEqual(json.loads(model.read_bytes())["textures"]["layer0"], "minecraft:item/amethyst_shard")

    def test_preserves_unicode_and_literal_tokens_in_name(self):
        output = self.root / "unicode"
        name = "蓝冰🧊 __CLASS_NAME__"
        neoforge_template.create_project(output, mod_id="ice_box", mod_name=name,
                                          mod_license="测试", parchment_version="2024.11.17")
        props = (output / "gradle.properties").read_text(encoding="ascii")
        self.assertIn(r"mod_name=\u84dd\u51b0\ud83e\uddca __CLASS_NAME__", props)
        self.assertIn(r"mod_license=\u6d4b\u8bd5", props)
        self.assertIn("parchment_mappings_version=2024.11.17", props)
        lang = output / "src/main/resources/assets/ice_box/lang/en_us.json"
        self.assertEqual(json.loads(lang.read_bytes())["item.ice_box.starter_token"], name + " Token")

    def test_rejects_invalid_java_package_or_build_version_before_writing(self):
        dest = self.root / "invalid"
        for args in (dict(group_id="example.class"), dict(moddev_version="2.0.150'"),
                     dict(mod_version="../1.0"), dict(mod_name="A\x00B")):
            with self.subTest(args=args):
                with self.assertRaises(neoforge_template.TemplateError):
                    neoforge_template.create_project(dest, mod_id="test_item", **args)
                self.assertFalse(dest.exists())

    def test_create_rejects_invalid_identifiers_and_existing_output(self):
        with self.assertRaisesRegex(neoforge_template.TemplateError, "mod_id"):
            neoforge_template.create_project(self.root / "bad", mod_id="Bad-ID", mod_name="Bad")
        with self.assertRaisesRegex(neoforge_template.TemplateError, "group_id"):
            neoforge_template.create_project(self.root / "bad", mod_id="good_id", mod_name="Good", group_id="bad")
        with self.assertRaisesRegex(neoforge_template.TemplateError, "mod_name"):
            neoforge_template.create_project(self.root / "bad-name", mod_id="good_id", mod_name='Bad "Name"')

        output = self.root / "existing"
        output.mkdir()
        with self.assertRaisesRegex(neoforge_template.TemplateError, "already exists"):
            neoforge_template.create_project(output, mod_id="good_id", mod_name="Good")

    def test_main_writes_machine_readable_summary(self):
        output = self.root / "arc"
        code = neoforge_template.main([
            str(output),
            "--mod-id", "arc",
            "--mod-name", "Arc Mod",
            "--group-id", "com.example.arc",
            "--version", "1.2.3",
        ])
        self.assertEqual(code, 0)
        self.assertIn("arc", (output / "gradle.properties").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
