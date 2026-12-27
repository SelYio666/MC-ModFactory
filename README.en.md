# MC-ModFactory 3.0.0

On Windows x64, extract the official MC-ModFactory-3.0.0.zip and run **一键安装.cmd**. The [installer](INSTALL.md) checks for Python and JDK 21, downloads verified private runtimes as needed and runs the sample GameTest. Open 新手制作向导 to create a project from a lamp, weapon or creature template. Use Ctrl K to find local resources and tools. AI is optional.

[简体中文](README.md) · [Contributing](CONTRIBUTING.md) · [Notices](THIRD_PARTY.md)

**Unofficial Minecraft tool. Neither Mojang nor Microsoft approves or is affiliated with this project.**

Turn a JSON definition into a Java project for Minecraft Java 1.21.1 and NeoForge 21.1.268. The generator creates items, food, solid blocks, recipes, textures, translations and a creative tab. A headless GameTest checks registration and recipe output IDs and counts. Menus and most messages are in Chinese.

## Version 3.0

Open 模型与动作转换 in the sunmint project to preview the original Starbud character. Bind it to tide, build and test, then press Y and F5 in game. Import PMX 2.0/2.1 and VMD 0002 as a skinned player mesh with up to eight actions. See the [conversion guide](MESH.md) for texture support, CLI commands and limitations. The generated NeoForge renderer supports SDEF, QDEF, constrained IK, VMD expressions, rigid bodies and cloth. Windows x64 clients can use the bundled Bullet 3.26 library for rigid and soft dynamics with nearby block collisions. Other platforms use the Java fallback. See [native build instructions](native/README.md). Live preview runs the bundled Bullet library in a local child process on Windows x64. Try 跳跃 (jump), 急停 (stop) and 复位 (reset). Java-target projects or unsupported platforms use a browser approximation. Toggle diffuse textures, IK, SDEF/QDEF and a skeleton overlay below the preview. Choose a flat floor, slab, stairs, wall or no terrain. Drag to rotate and use the wheel to zoom. These controls are temporary. Set exported features on the left before converting. Large models may be sampled and textures downscaled. The preview uses simplified lighting and movement interpolation. Test the exported model in game. Dense obstacles and repeated abrupt movements can still cause clipping. The importer can recover unique truncated VMD names and relocate textures within an uploaded archive. Select a PMX bone by zero-based index with an alias such as {"Arm":"#12"}. Missing images can fall back to the material tint. Reimport original PMX files to recover parameters omitted by older exports.

Open 多 AI 生产中心 to plan a batch. Two separate Foreman routes are required for creation and review. Use individual approvals or authorize one batch to generate drafts, review, back up the project, apply and build. Doubao Work Kimi K3.2 Flash is available as a separate route. Foreman stores tasks locally in plaintext. Providers may process prompts remotely and charge for them. An optional correction adds at most one request per batch. Stopping prevents later steps and cannot recall submitted jobs.


The project home page links to the resource editors, preflight checks, recent builds and configuration history. Open 发布前检查 before building. The generator checks local item and block sprite paths against the 1.21.1 atlas directories. 恢复配置 lists up to 40 backups and restores project.json only. External PNG files, plugins and build outputs stay in place. Copy the entire project before migrating.

## Optional AI tools

Use the optional Foreman bridge to draft a character, weapon, mob, skill tree or skeletal clip. Preview what will be sent, then validate and review the response before saving. Failed builds can be analyzed manually or through a per-project opt-in for this workbench session. The local runner may contact cloud services and stores plaintext prompts and responses. See the [guide](AI.md). Manual editing and building work without Foreman. Pine Grove is a second playable example.

On the Sunmint home page, choose 角色 to open the first of two playable characters. Edit a 64 × 64 skin, animate six vanilla player parts, connect skill nodes and customize a combat HUD for up to eight characters. Press Y to cycle through the roster and back to the original player. Press K to learn skills. Progress is per character. Enable an independent combat profile for energy and cooldowns per character. Import a Blockbench cube model, edit rotation, position and scale on up to 32 bones and configure switch attacks. Hit a hostile mob in the demo and press Y during the timed window to trigger the incoming character’s link attack. See the [model and relay guide](RELAY.md). See the [character guide in Chinese](CHARACTERS.md) and [sample character](examples/tide.character.json).

Select the sword (曙光短剑) under 武器 to open the advanced combat editor (进阶战技). In game, press V to dodge, hold C and release to attack, or press G for an ultimate. Change the bindings in Controls. Energy persists across logins and respawns by default. See the [advanced guide](ADVANCED.md) and [Solstice plugin](examples/solstice.plugin.json).

Open 战技工坊 and select 逐风挑击 to edit the launch skill and its particles. Sneak and right-click on solid ground to launch. Land two airborne melee hits and right-click before landing to slam. The server tracks hits, energy, cooldowns and up to six ordered branches. Energy is per player and item type. Session-only mode is optional. Use 编辑动作 to edit the air sequence. See the [guide](ARTS.md) and [Prism plugin](examples/prism.plugin.json).

Import Blockbench 4/5 cube projects or a GeckoLib-style geometry file with an animation JSON. Rotation, position and scale are sampled on the game tick grid. Blockbench cubes accept up to eight embedded or manually selected PNG sheets with per-face UVs, flips and quarter turns. Select the PNG alongside the model for external textures. Use 8-bit RGB or RGBA non-interlaced PNGs up to 512 pixels per side. Convert box UVs to per-face UVs before importing. Use unique texture filenames. Meshes and Molang expressions are unsupported. See the [Chinese guide and examples](INTERCHANGE.md).

## Models and abilities

Open the Sunmint demo to edit a seven-bone guard. Drag to orbit, scroll to zoom and click to pick a box. Choose idle, walk or attack, scrub the timeline and edit XYZ rotation keys. The weapon editor supports static 3D boxes and one base right-click skill plus optional branches per weapon. Sweep, pulse and self-heal use server-side checks. Skills and models work without GeckoLib.

Import [Foundry](examples/foundry.json) from the plugin manager or load a [rig](examples/sentinel.model.json) in the mob editor. The model format is specific to this tool. The editor can also export numeric animation tracks. See the [Chinese creation guide](MODELING.md).

## Presets

Create five melee weapon shapes, four wearable armor slots and mobs based on zombies, spiders or cows. Configure stats, colors, drops and crafting recipes. Weapon shapes use sword or axe mechanics. Worn armor uses the selected material. Use spawn eggs or /summon for mobs. Natural spawning is outside this release.

Open 插件管理 and import [Aurora](examples/aurora.json). Enable it for this project and click any preset. API 1 accepts data-only JSON manifests under plugins/PLUGIN_ID/plugin.json. Saved entries stay editable and buildable without the plugin. See the [Chinese field reference](PLUGINS.md). The headless tests also check gear attributes, spawning and egg mappings.

## Graphical workbench

Run `python -B -X utf8 workbench.py` or double-click 启动 MC-ModFactory.cmd on Windows. The Chinese interface opens in your default browser on an ephemeral local loopback port. Keep the terminal open and exit with the power button or Ctrl+C. Use the top-left project switcher to create a project, + to add resources, and Ctrl+S to save. The 3×3 crafting grid accepts project and vanilla IDs. The build dropdown offers source generation, JAR compilation and headless GameTest. Online initialization is explicit via the environment panel. The previous terminal menu remains available through 启动 命令行.cmd.

## Quick start

Python 3.11 or newer is enough for validation and source generation. Use python3 on systems where python is unavailable.

```sh
python -X utf8 factory.py new tealcraft --name "Teal Workshop"
python -X utf8 factory.py check tealcraft
python -X utf8 factory.py generate tealcraft
```

Edit projects/tealcraft/project.json. See [the sample](projects/sunmint/project.json) for shaped, shapeless and furnace recipes. Use lowercase IDs and underscores. Vanilla ingredients use the minecraft namespace. Optional custom textures go in projects/tealcraft/textures/ID.png. Use square non-interlaced RGB or RGBA PNGs with 8-bit channels and power-of-two dimensions from 16 to 512 pixels.

Install a 64-bit JDK 21, set JAVA_HOME and run the following commands. The first command permits dependency downloads and tests sunmint. The bundled Gradle Wrapper can download Gradle 9.2.1 if needed. On Linux, if the archive extractor dropped permissions, run `chmod +x gradlew` first.

```sh
python -X utf8 factory.py setup --online
python -X utf8 factory.py test tealcraft
python -X utf8 factory.py verify builds/tealcraft/r002
```

Each generation or build gets a fresh rNNN directory. Use the actual output path with verify. Normal build and test commands use offline mode. A successful GameTest builds a local index of vanilla items. Before that, only syntax is checked for vanilla IDs. Client visuals and gameplay require manual testing. To play, copy just the mod JAR into a compatible test instance.

## License

The generator and sunmint sample use the [MIT license](LICENSE). A new project's metadata defaults to All Rights Reserved. Choose the terms for your own work and keep applicable notices for reused code. See [third-party terms](THIRD_PARTY.md).
