# 崩坏相关本地工程复用评估

## V2.2 AI 接口

从 V2.1 分发清单建立独立目录。沿用工作台的角色、骨骼、装备、生物和项目校验器、版本摘要与保存备份。Foreman 只通过本地接口调用，未引入其他工程的源码、素材、凭据或程序。详见[AI 助手](AI.md)。

## V2.1 复查与实现

建立独立目录前，先查看本地 MC-Herrscher-Combat 和 MC-Combat-Relay 的实现，再从 V2.0 分发清单复制基础文件。

- DuoCombat.java 的 switchTo 在换人前保存能量与不同的就绪时间。这里用模组、玩家、角色 ID 定位持久化数据，调整顺序不改变归属。临时动作在换人时清理。
- Relay.java 的 open、swap、follow 分别控制触发窗口、换人决策和延时攻击。这里由离场角色定义触发条件，入场角色定义招式。窗口、延迟命中和扣能由服务端控制。
- ActorRenderer.java 和 DuoVisual.java 提供了分层变换与武器握点的参考。新版沿用工作台的方块、逐面 UV、多贴图打包与时间采样代码，在客户端驱动玩家模型。保留原版六部位作为回退。
- 没有复制参考项目的 Java 文件、素材、角色表、动作曲线或额外运行库。示例披风、下摆、头饰和入场动作单独制作。

## V2.0 复查与实现

建新目录前只读检查了本地崩坏战斗工程和生成工具。新版从 V1.9 的分发清单复制基础文件。以下复用的是设计思路。角色配置、皮肤、动作和运行时代码均在新项目中制作。

| 查看的文件 | 本版采用的做法 |
|---|---|
| MC-Herrscher-Combat 的 DuoCombat.java | 参考换人冷却与离场清理。扩展为 1–8 名角色加原玩家，按角色 ID 保存成长，按武器共享能量和冷却 |
| DuoHud.java | 参考 GuiGraphics 的状态条绘制。把锚点、边距、宽度、配色和显示项交给角色编辑器 |
| DuoVisual.java、MC-Factory 的 ActorRenderer.java 与 BladePose.java | 参考按时间采样姿态。通过客户端注入驱动六个玩家部位，复用原版玩家渲染和装备 |
| V07SkillConfig.java、MC-Factory/quests/generator.py | 参考配置校验和前置依赖检查。所查文件中没有可直接迁入的完整技能树，另行实现节点、学习界面、服务端扣点和战技解锁 |

未移植原作角色、战斗数值表、资源或专属依赖。旧版工程与参考工程继续留在原目录。

## V1.9 复查与实现

先只读复查本地崩坏战斗源码与校验工具，再按 V1.8 分发清单建立独立目录。沿用可配置的判定规则，重新编写运行时与示例。未带入参考工程的源码、角色或贴图。

| 参考位置 | 本版处理 |
|---|---|
| MC-Factory 的 EvadeFrame.java、FieldCombat.java | 采用保护窗口与完美窗口分层判定，按服务器刻判断，单次闪避最多回能一次 |
| MC-Herrscher-Combat 的 DuoCombat.java 与 DuoTiming.java | 区分按住、松开、爆发三种请求。保留冷却与能量前置检查，并把倍率和增益交给创作者设置 |
| MC-Factory 的 Relay.java | 参考重连后恢复数值和冷却期限的原则。原记录只用于活动会话，V1.9 改用 NeoForge 玩家持久数据，临时动作不回放 |
| MC-Model-Desk 的 assetcheck.py | 旧检查器限制单图，V1.9 新增多来源解析、按材质尺寸归一化和带边缘扩展的图集生成 |

## V1.8 复查与实现

先只读检查本地崩坏工程，再按 V1.7 源码清单创建独立副本。用本机的 drone.bbmodel 验证 8×8 内嵌图读取。分发内容使用工具自有方块、原创像素图案与独立参数，未收录参考工程的源码或素材。

| 参考位置 | 采用方式 |
|---|---|
| MC-Model-Desk 的 assetcheck.py | 检查逐面 UV 范围、单图引用。新增坐标归一化、镜像和四分之一圈旋转，分别写入物品模型和生物顶点 |
| MC-Factory 的 effects/presets.py 和 SkyCombat.java | 分离粒子预算与伤害判定。保留空间检查的思路，挑空前检查头顶碰撞 |
| MC-Herrscher-Combat 的 ArcKit.java、FlameAir.java | 命中积能、限额、消耗前检查、落地退出空连。能量按玩家和物品类型隔离 |
| DuoTiming.java、DuoCombat.java 和 DuoHud.java | 将命中衔接窗口转换为可排序的通用条件。由服务端匹配并通过动作栏提示 |

## V1.7 复查与实现

先检查了本地崩坏相关工程、MC-Character-Kit 和 MC-Model-Desk，再从 V1.6 的分发清单新建独立副本。仅复用处理思路，不复制角色工程、动画、音频、贴图或专属数值表。

| 只读参考 | V1.7 处理 |
|---|---|
| characters/pipeline.py、assetcheck.py 和角色工具的 rig 处理 | 按 UUID 解析分组，绝对轴心转为局部轴心。以本地 drone 模型的 Blockbench 和 GeckoLib 两组输入交叉核对，方块几何与动作一致。测试原件未分发 |
| BladePose.java、ActorRenderer.java | 参考向量时间采样和旋转方向。用工作台数据和原生 ModelPart 驱动旋转、位置、缩放，导入时按三个动作槽筛选 |
| MC-Herrscher-Combat 的 ArcKit.java、FieldCombat.java | 采用命中衔接窗口、末段回绕和离开重置。每个玩家的进度由服务端管理，不继承原项目专属能量、按住派生和角色状态 |
| TrainingHud.java 和 BladeSight.java | 旧工程包含替身及角色渲染条件。本版单独实现玩家第一人称物品变换与第三人称主手姿势，避免隐藏或替换玩家 |

[查看格式范围和游戏测试步骤](INTERCHANGE.md)

## V1.6 复查与实现

先只读检查 MC-Factory、其 n5_v13_factory 工程与 MC-Herrscher-Combat，再从 V1.5 源码清单复制出新目录。对照以下文件重新实现了通用部分。

| 查阅位置 | 本版做法 |
|---|---|
| characters/pipeline.py、animations/retarget.py、pose_audit.py | 采用父子骨骼、局部旋转、时间插值及引用校验。采用方块、轴心和纯色图集，未移植角色资产、动作数据、逆运动学或碰撞扫描 |
| Actor.java、ActorRenderer.java、BladePose.java | 沿用模型与动作分离、按状态选片段、武器跟随手臂的思路。使用原生 ModelPart、HierarchicalModel、MobRenderer。没有附带 GeckoLib 或崩坏角色工程 |
| skills/generator.py、V07SkillConfig.java、FieldCombat.java 和战斗项目中的技能类 | 用可检查的参数描述技能，区分视觉表现和服务端结算。采用一次性右键触发、主手和冷却检查，未引入角色专属成长、连携、能量表与多段命中逻辑 |

守卫模型、短剑、旋转轨道及技能参数为独立示例。V1.6 采用专用 JSON 结构，不读取上述工程素材。详见 [制作指南](MODELING.md)。

## V1.5 复用记录

本次先只读检查了 MC-Factory、其 n5_v13_factory 生成工程与 MC-Herrscher-Combat，再在独立的 V1.5 目录中实现新功能。以下是复用范围和取舍。

| 查阅位置 | 可复用部分 | V1.5 处理 |
|---|---|---|
| MC-Factory 的 weapons/templates.py、schemas | 按武器原型设置基础距离，再允许条目覆盖 | 单手剑、大剑、长枪、镰刀的起始距离分别为 3、3.8、4.4、4.2 格。使用 armory 预设和通用主手属性生成器 |
| enemies/generator.py、EnemyCatalog.java | 用原型与可编辑数值描述生物 | 项目中保存 species、生命、速度、伤害、防御与掉落项，按需生成注册和资源文件 |
| CastMod.java、ActorRenderer.java 与战斗工程注册逻辑 | 延迟注册，实体属性和客户端渲染分开挂接 | FactoryMobs 处理实体与刷怪蛋，FactoryMobClient 只在客户端注册渲染器 |
| Armory.java、Sentinel.java | 成长、角色专有战斗行为与项目配置耦合 | 未带入指定角色、成长数据、专属技能、GeckoLib 模型和动画。护甲按 NeoForge 的材质与装备槽位单独实现 |

V1.5 可以直接生成独立工程，无须安装上述项目。除通用设计与部分武器距离参数外，本次未把崩坏工程源码、角色、模型、贴图、音频或资源包复制到分发目录。图标与生物皮肤由 core/pixels.py 生成。原版生物模型和行为由游戏运行时提供。

项目与插件的边界见 [插件指南](PLUGINS.md)。后续如要扩展角色专属行为，需要另行设计行为接口、依赖版本和客户端动画验证流程。
