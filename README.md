# MC-ModFactory 3.0.0

[English](README.en.md) · [参与开发](CONTRIBUTING.md) · [版本记录](CHANGELOG.md) · [许可说明](THIRD_PARTY.md)

**非 Minecraft 官方产品。未获 Mojang 或 Microsoft 批准，与两者无关联。**

用图形工作台或 JSON 定义物品、食物、方块、武器、护甲、生物、角色和配方，生成独立的 Minecraft Java 1.21.1 / NeoForge 21.1.268 工程和 JAR。包含创造模式标签、中英翻译、可替换像素贴图和无界面 GameTest。生成源码只需要 Python 3.11+ 标准库。

## V3.0 快速体验

1. Windows x64 下载正式版中的 **MC-ModFactory-3.0.0.zip**，完整解压，双击 **一键安装.cmd**。安装器按需准备 Python 和 64 位 JDK 21，联网下载构建依赖，运行示例测试后打开工作台。详见[安装与重试](INSTALL.md)。
2. 点击「新手制作向导」。选宝石与灯、武器或生物，填写名称和唯一 ID，调整数值与颜色，检查预览后创建新项目。只创建项目不需要 AI 账号或联网。
3. 在首页按类别查看资源，按 **Ctrl K** 搜名称、ID 或功能。选择「检查项目」，再点「构建并测试」。通过后到「构建记录」打开输出目录。
4. 可选的 [多 AI 生产中心](PRODUCTION.md) 支持豆包工作 Kimi K3.2 Flash。生成本地计划后可逐轮确认，或选「自动制作并测试」，一次授权后完成派单、校验、独立评审、备份写入和构建核验。需要另行配置本机 Foreman 和至少两个可用入口，可能消耗云端额度。

## 体验自定义模型

打开「日光薄荷」并进入 [模型与动作转换](MESH.md)。星芽的围巾带有菱形织纹。拖动旋转，滚轮缩放，暂停后切换贴图、IK、SDEF / QDEF 与骨架，对照同一帧的形变。勾选「实时物理」，选半砖、楼梯或墙面，再点击「跳跃」或「急停」查看围巾和挂坠。点击「复位」重新模拟。选择刚体、布料、骨骼 IK 和表情设置，确认绑定到潮汐剑士，再构建并测试。游戏内按 Y 切换角色，按 F5 查看第三人称外观。可以换用自己的 PMX 模型、贴图和 VMD 动作。仅转换和预览不需要 JDK、AI 账号或联网。画面下方的开关只影响预览。左侧设置经转换并绑定后用于构建。Windows x64 默认启用 Bullet 3.26，可选择地形碰撞、约束迭代和 Java 兼容模式。物理由客户端独立模拟。参阅[功能说明和旧版迁移](MESH.md#模拟和蒙皮)。

在生产中心也可以离线检查 PMX、VMD 或模型 ZIP。

## 手动启动与迁移


1. 解压完整目录，安装 Python 3.11 或更新版本，双击 **启动 MC-ModFactory.cmd**。打开「项目首页」后，可从左上角切换项目，也可直接点击任一资源卡片。
2. 在「日光薄荷」点击「发布前检查」。检查覆盖工具链、资源、图集、许可字段、战技消耗、连携、握点和技能树。许可字段只表示项目填写了声明，素材授权需另行确认。
3. 准备 JDK 21。第一次构建请打开「环境配置」选择「联网初始化并测试」。已缓存依赖时直接点「构建并测试」。完成后在「构建记录」校验 JAR 并打开目录。
4. 只想制作模型或生成源码时，无需连接 AI。点「构建 JAR」右侧箭头，选择「生成源码」。

**从旧版本迁移**　关闭旧工作台，将自己的项目目录复制到新版本 projects 下，保留原目录。若与示例同名，请在另一份解压目录中操作并先移出同名示例。外部插件请单独导入。不要覆盖旧版源码或用两个工作台同时编辑一份项目。

**恢复配置**　每次保存先备份当前 project.json。在首页点「恢复配置」，选择时间并确认。恢复时会再次备份，因此可撤回。列表最多显示最近 40 条可读取的备份，历史文件仍留在项目的 history 下。恢复只替换配置，不回滚外部 PNG、插件或构建产物。迁移前请另外复制整个项目文件夹。详情见[发布检查和测试范围](RELEASE.md)。

## 可选的 AI 辅助制作

双击「启动 MC-ModFactory.cmd」，点击「✦ AI 助手」。选择引擎和任务，输入「做一把钻石长剑，右键横扫 4 格，冷却两秒」。先预览发送内容，确认后等待生成。核对属性，再点「应用到当前草稿」。保存后可构建并测试。

[AI 助手与自动诊断](AI.md) · [松风林地示例](projects/pinegrove/project.json)

AI 功能使用可选的本机 Foreman 和 Node.js。模型可能调用云端服务并产生费用。自动诊断默认关闭。未安装 Foreman 时仍可手工制作、导出并编译。

## 角色与战斗

双击「启动 MC-ModFactory.cmd」。进入日光薄荷首页，点击「角色」打开「潮汐剑士」。可直接修改皮肤、全身动作、技能树和战斗 HUD，或新建自己的角色。点击「保存更改」，再选择「构建并测试」。在游戏中按 Y 轮换角色，按 K 学习技能，F5 查看第三人称动作。每个项目最多 8 名角色，可选原版六部位或导入自定义方块骨架。

打开「玩家模型」导入 Blockbench 或 GeckoLib 格式文件，在「全身动作」编辑披风、握点和头饰。在「切换与连携」配置角色能量、冷却倍率、入场招式与连携窗口。用示例角色打中敌怪，在 HUD 倒计时结束前按 Y 试用下一人的连携攻击。

[自定义模型与连携教程](RELAY.md) · [十三骨骼示例](examples/mariner.model.json)

[角色制作与游戏教程](CHARACTERS.md) · [潮汐剑士](examples/tide.character.json) · [余烬守卫](examples/ember.character.json) · [本地复用评估](REUSE.md)

在「武器」中选择曙光短剑，打开「进阶战技」。游戏中按 V 闪避，按住 C 蓄力、松开攻击，按 G 施放大招。按键可在游戏中修改。能量默认跨登录和重生保留，也可切换为仅当前生命。

[进阶战技与多贴图教程](ADVANCED.md) · [日冕战技插件](examples/solstice.plugin.json) · [三贴图战斧](examples/solstice.bbmodel) · [三贴图生物](examples/firewing.bbmodel)

切换到「战技工坊」，点击「逐风挑击」调整粒子效果和能耗，在「空中连招」下点击「编辑动作」修改三段空连。右键依次检查分支条件，未匹配时使用基础技能。

[战技与原图教程](ARTS.md) · [棱光战技插件](examples/prism.plugin.json) · [带图武器](examples/prismblade.bbmodel) · [带图生物](examples/prismwing.bbmodel)

「挥剑与连招」可切换地面和空中轨道。点「连播」预览对应动作，选中某一段编辑旋转、时长及伤害倍率。

[Blockbench、GeckoLib 和连招教程](INTERCHANGE.md) · [风铃剑阵插件](examples/windbell.plugin.json) · [三段连招](examples/cascade.combo.json)

在生物的「模型与动画」中点击「导入模型 / PNG / 动画」，选择 [Blockbench 示例](examples/windbell.bbmodel)，或同时选择 [几何文件](examples/windbell.geo.json) 和 [动作文件](examples/windbell.animation.json)。Blockbench 方块支持最多 8 张内嵌或手选 PNG 与逐面 UV。动画支持数值轨道，不执行动态表达式。

[模型、动画和技能制作教程](MODELING.md) · [星辉铸造所插件](examples/foundry.json) · [守卫模型](examples/sentinel.model.json) · [短剑模型](examples/saber.model.json)

新建项目后，在「插件管理」导入 examples/foundry.json 并启用，即可复用本版预设。原有的三组内置预设也能在创建后添加模型或技能。

| 内置插件 | 可制作的内容 |
|---|---|
| 锻造工坊 | 单手剑、大剑、长枪、战斧、镰刀，支持伤害、速度、距离和耐久 |
| 护甲工坊 | 头盔、胸甲、护腿、战靴，支持材质、防御、韧性和击退抗性 |
| 生物图鉴 | 僵尸、蜘蛛、牛三种原型，支持属性、配色、刷怪蛋和单项掉落 |

[插件指南](PLUGINS.md) · [极光远征示例插件](examples/aurora.json) · [崩坏源码复用评估](REUSE.md)

插件使用 JSON 数据预设，按项目启用，停用后保留已保存的内容。当前武器使用剑或斧的近战机制，护甲穿戴外观沿用基础材质，生物可替换模型并保留原型行为。使用刷怪蛋或指令召唤，未配置自然刷新。

## 打开图形工作台

1. 安装 [Python 3.11+](https://www.python.org/downloads/)。把完整目录解压到可写的短路径，Windows 双击 **启动 MC-ModFactory.cmd**。也可以从项目根目录运行 `python -B -X utf8 workbench.py`。
2. 工作台会在默认浏览器打开本机页面，服务只绑定 127.0.0.1 的临时端口。若没有自动打开，请复制启动窗口中的本地网址。使用期间保留启动窗口。完成后使用右上角电源按钮或在启动窗口按 Ctrl+C，单独关闭标签页不会结束服务。
3. 点击左上角项目名称，选择 **新建项目**。填写中文名与小写英文 ID，例如 tealcraft。初始模板包含晶石、晶石灯与两条配方。需要继续旧项目时，把自己的项目目录复制到新版 projects 下，刷新后切换。请保留旧版原件。
4. 点击左侧 **项目资源** 旁的加号，新建物品、食物、方块、武器、护甲、生物或配方。右侧实时显示实际 PNG 像素预览、堆叠数量和关联配方。已有资源 ID 锁定，可在更多菜单复制配置为新资源。自定义 PNG 需为副本单独导入。
5. 用 **保存更改** 或 Ctrl+S 写入配置。修改前的配置及被替换的贴图在项目 history 目录内。表单与 JSON 标签共用草稿。不同窗口同时编辑时，后保存的窗口会提示磁盘冲突。切换项目前请保存，避免丢失草稿。
6. 点击 **检查项目** 验证引用和配置。右上角构建菜单可选择生成源码、构建 JAR、构建并测试。构建期间可浏览，保存请等任务完成。通过 **构建记录** 查看日志、核验产物或打开目录。非 Windows 系统会显示路径。
7. 构建需要 [64 位 JDK 21](https://adoptium.net/temurin/releases/?version=21)。首次构建可点击左下角环境状态，选择 **联网初始化并测试**，会下载 Gradle 与游戏构建所需依赖。已缓存的环境可直接离线构建。工具不会自动安装模组或修改游戏存档。

## 使用示例模组

选择日光薄荷并执行构建，在 builds/sunmint/ 最新编号目录中取出 JAR。将其放入兼容的测试实例 mods 目录，同一模组 ID 只保留一个版本。

测试示例时，使用上面步骤生成的日光薄荷 JAR。在创造模式找“日光薄荷”标签，或在允许指令的世界中执行下列命令。

```text
/give @s sunmint:sun_shard 4
/give @s sunmint:mint_candy 2
/give @s sunmint:sun_tile 1
/give @s sunmint:dawn_sword
/give @s sunmint:dawn_greatsword
/give @s sunmint:dawn_spear
/give @s sunmint:prism_helmet
/summon sunmint:slate_guard ~ ~ ~
```

| 演示配方 | 产物 |
|---|---|
| 用熔炉或高炉烧炼 1 个紫水晶碎片 | 1 个日光晶片 |
| 糖和海带无序合成 | 2 颗薄荷糖，每颗恢复 4 点饥饿值 |
| 4 个日光晶片摆成 2×2 | 1 块亮度 14 的日光灯砖 |
| 1 块日光灯砖无序分解 | 4 个日光晶片 |
| 同一列由上到下摆放日光晶片、日光晶片、木棍 | 曙光短剑 |
| 第一行放三个日光晶片，第二行两侧各放一个 | 棱光头盔 |

## 配置项目

对照 [示例项目](projects/sunmint/project.json) 修改 projects/项目ID/project.json。项目 ID 与目录名一致，长度 2 到 32 个字符。条目 ID 长度 1 到 48 个字符。两者均用小写英文字母开头，后续只用小写字母、数字、下划线。物品、方块、武器、护甲和刷怪蛋共用物品注册表，ID 不能重复。配方 ID 单独管理。

| 字段 | 用法 |
|---|---|
| id / name / en | ID、中文名、可选英文名。缺少英文名时使用中文名 |
| version / license | 版本写成 1.0.0。许可字段默认 All Rights Reserved，按自身发布需求修改 |
| items | 普通物品或食物数组。stack 默认 64，可填 1 到 99。style 可选 gem、candy、ingot |
| food | 在物品里增加此对象即可食用。nutrition 为 1 到 20 点饥饿值，saturation 是饱和度系数 |
| blocks | 完整立方体，破坏后掉落自身。hardness 为硬度，resistance 为爆炸抗性，light 取 0 到 15 |
| color | 十六进制颜色，例如 #56DDB2。使用内置像素图案时生效 |
| weapons / armor / mobs | 可选数组。每项按插件指南的 entry 结构填写 |
| plugins | 可选的已启用插件 ID 数组，省略时启用三个内置插件 |
| recipes | 配方数组，可留空。整个项目至少有一项可注册资源 |

**自定义贴图** 放在 projects/项目ID/textures/条目ID.png。例如 projects/sunmint/textures/sun_tile.png。支持 16、32、64、128、256、512 像素的正方形非交错 8 位 RGB 或 RGBA PNG。工具原样复制图片。没有自备图片时自动生成 16×16 像素图。

### 配方规则

项目内材料和产物可以用短 ID，如 crystal，也可用本项目的完整 ID。原版材料必须带 minecraft: 前缀。产物必须为本项目物品、方块、武器、护甲或刷怪蛋。武器和护甲一次只可合成一件。当前不支持其他模组材料和标签。配方不会自动解锁到配方书，玩家可以手动摆放合成。

| type | 字段和限制 |
|---|---|
| shaped | pattern 是 1 到 3 行等宽字符串，最大 3×3。空格表示空位，其他符号必须与 key 一一对应。工作台中直接点选 3×3 格子。命令行菜单用 / 分行、点号表示空位 |
| shapeless | ingredients 包含 1 到 9 份材料，重复材料写多次 |
| smelting / blasting | 熔炉或高炉，ingredient 为一份材料 |
| smoking / campfire_cooking | 烟熏炉或营火，ingredient 为一份材料 |

合成产量 count 默认 1，不得超过产物堆叠上限。烧炼产量固定 1，time 单位为游戏刻，JSON 中省略时取 200，xp 默认为 0。

## 构建文件与校验

每次生成都会新建 builds/项目ID/r001、r002 等目录，不会覆盖旧版。失败时先看 report.json 和 gradle.log。只有通过相应检查的构建才会输出 JAR。

- source 是完整 Gradle 工程，包括 Java 源码、资源、测试和 factory-project.json 配置快照。需要二次开发时把 source 复制到其他位置，用 JDK 21 和 Gradle 9.2.1 打开。使用 `./gradlew build` 构建，使用 `./gradlew runClient` 调试。Windows 下将 ./gradlew 换成 .\gradlew.bat。保留导出的许可证目录。
- plan.json 保存工单依赖、计划指纹和逐文件摘要。report.json 保存状态、版本、测试结果和 JAR 的 SHA-256。verify 对比构建快照和成品，直接修改 source 后校验会提示有变化。
- 如需恢复旧配置，把对应 source/factory-project.json 另存为项目的 project.json。自定义贴图可从 source/src/main/resources/assets/项目ID/textures/item 或 block 取回。
- GameTest 会在示例工程中检查连招推进、倍率、超时、切换重置以及三种右键技能的目标、冷却、耐久和关键帧插值。另检查物品和方块注册、武器与护甲属性、生物创建与刷怪蛋关联，以及每条配方的输出 ID 和数量。它使用生成的工程运行，测试类被排除在正式 JAR 外。客户端显示、手动合成、进食效果和掉落需要游戏内试玩确认。

## 命令行

原有控制台菜单可双击 **启动 命令行.cmd** 进入。也可在 MC-ModFactory 目录打开 PowerShell。下列命令按需单独运行。

```powershell
python -B -X utf8 factory.py doctor
python -B -X utf8 factory.py list
python -B -X utf8 factory.py new tealcraft --name "青晶工坊"
python -B -X utf8 factory.py check sunmint
python -B -X utf8 factory.py plan sunmint
python -B -X utf8 factory.py generate sunmint
python -B -X utf8 factory.py build sunmint
python -B -X utf8 factory.py test sunmint
python -B -X utf8 factory.py verify builds/sunmint/r001
python -B -X utf8 -m unittest discover -s tests -v
```

## 配置与排错

- 首次 GameTest 成功后，工具在 .local/items-1.21.1.txt 写入本机原版物品索引。随后会在生成前发现未知材料。缺少索引时只检查原版 ID 语法，并提示先执行 setup。普通 build 不启动游戏，无法验证配方加载。
- 默认 build 和 test 使用离线模式。换机器后重新执行 setup --online。使用可信来源的项目与构建脚本，首次初始化前确认可以访问相关依赖仓库。下载和编译超时分别请检查网络与系统资源，完整日志位于构建目录的 gradle.log。
- JDK 目录可用 local.example.json 为模板写入 local.json 的 jdk 字段。兼容已有 MC-Workshop 的 jdk21、gradle 和 .cache 目录。优先顺序为 FACTORY_WORKSHOP、local.json 的 workshop、同级 MC-Workshop、local.json 的 jdk、JAVA_HOME、PATH 中的 javac。若本地配置已过期请手动修正。
- 手动改动配置前请备份。迁移 1.0 的项目时，仅复制自己的项目目录到 projects 下，重建源码并重新测试。从 V1.1 起，工单摘要算法已变更，旧构建请用旧工具校验。
- 仅提交样例与内置插件。用户项目、导入的插件、本机配置、缓存、构建结果和游戏资产均在发布清单之外。不要在示例配置里放个人信息。需要导出可分享的工具包时查看 [发布检查清单](RELEASE.md)。

## 许可

本项目和 sunmint 示例采用 [MIT](LICENSE)。新建模组默认填写 All Rights Reserved，可按自身需求修改。使用工具不会自动改变你原创内容的许可。导出的工程与 JAR 携带复用代码所需的许可声明。详情见 [第三方材料与生成内容](THIRD_PARTY.md)。

本版限定 NeoForge 1.21.1，未提供多加载器、AI 自动编程、任意网格导入或一键发布。
