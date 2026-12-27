# 把 PMX 和 VMD 用在玩家角色上

V2.5 在本机将 PMX 网格、主 UV、漫反射材质、骨骼及顶点权重转换成 NeoForge 模组内的 JSON 网格和 PNG 贴图。VMD 位移和四元数作为动作轨道保存在同一文件中。工作台生成配套的 Java 渲染器。游戏运行时只需要这个项目的 JAR、Minecraft 1.21.1 和 NeoForge 21.1.268。

## 体验星芽

1. 双击「启动 MC-ModFactory.cmd」。打开「日光薄荷」，从侧栏进入「模型与动作转换」，选择「潮汐剑士」。未绑定模型的角色会自动预览原创机械精灵星芽。也可点「试用星芽示例」。
2. 拖动模型可旋转。暂停或拖动进度条查看某一帧。确认绑定后从顶部构建菜单选择「构建并测试」。如果是首次安装，先按 [环境配置](README.md) 安装 JDK 21 并联网初始化。
3. 把构建记录中的 sunmint JAR 放入独立的 NeoForge 测试实例 mods 目录，移走同 ID 的其他版本。进世界后按 Y 切换到「潮汐剑士」，按 F5 切换第三人称。多人体验时所有客户端和服务端使用同一个 JAR。

## 导入自己的模型

- 一次选中 PMX、贴图和可选的 VMD，或直接选择保留原目录结构的 ZIP。优先按 PMX 相对路径找图，再按忽略大小写的完整路径和唯一文件名查找。歧义会阻止转换。多个模型或动作共存时展开「包内路径与骨骼映射」，填入完整包内路径，例如 `hero/body.pmx` 和 `motions/run.vmd`。
- 默认按模型包围盒高度等比缩放为 1.8 格，中心平移到玩家脚下。模型比例只影响外观，游戏碰撞箱保持原样。先查看警告，检查贴图和骨骼是否匹配，再确认绑定。浏览器按材质色显示，大模型预览抽样，JAR 保留完整三角网格和贴图。
- 直接导入 PMX 会整体替换之前的转换模型及动作。单独上传 VMD 会沿用已绑定的 PMX，更新选中的单个动作。包中两者都有时可选「仅更新动作」或「仅导入模型」。空骨骼轨道文件只含表情或镜头时，请用仅模型模式。
- 轨道按骨骼原名、英文名和可选的名称映射匹配。映射是一个 JSON 对象，例如 `{"センター":"Center","右腕":"Arm_R"}`。未匹配的轨道会产生提示，无匹配会停止转换。先确认源和目标骨架具有兼容的姿势与层级。名称映射不会重新设计骨架。
- 「解除模型绑定」可恢复原角色外观。每次确认会备份项目配置，旧包仍保存在项目的 meshes 目录。迁移时请复制整个项目目录。只复制 project.json 或角色 JSON 会丢失网格包。

## 命令行

在工作台根目录运行。示例使用 PowerShell。省略 `--apply` 时只检查和预览统计。

```powershell
python -B -X utf8 factory.py mesh sunmint tide --demo --apply
python -B -X utf8 factory.py mesh sunmint tide hero.zip --model "hero/body.pmx" --static --height 1.8 --apply
python -B -X utf8 factory.py mesh sunmint tide run.vmd --clip walk --aliases bones.json --apply
python -B -X utf8 factory.py mesh sunmint tide combo.zip --motion-only --motion "moves/slash.vmd" --clip attack --apply
python -B -X utf8 factory.py test sunmint
```

| 动作槽 | 触发方式 |
|---|---|
| idle、walk | 玩家待机、行走，按世界时钟循环播放 |
| attack | 根据挥手进度播放 |
| dodge、charge、ultimate | 角色执行对应战斗动作 |
| entry、link | 角色切换技与连携动作 |

缺少专用动作时可回退到待机。动作槽只负责显示，仍需在技能和武器编辑器配置触发条件。默认角色有自定义方块模型时，本页的网格优先。潜行、游泳、骑乘、滑翔、使用物品等特殊姿态回退原有渲染路径。右手挂点识别右手首、Hand_R、r_hand、right_hand、right wrist，骨架差异可能需要调整握持方向。

## 文件与边界

- 输入支持 PMX 2.0/2.1、VMD 0002，按每秒 30 帧换算。轴向转换为 (x,y,-z)，四元数转换为 (-x,-y,z,w)。保留三角网格，按层级计算骨骼变换，最多使用四骨权重。区间位移采用线性插值，四元数采用球面插值。SDEF 和 QDEF 按线性混合蒙皮近似。暂不求解 IK、刚体、软体、形态键、附加变换、VMD 贝塞尔曲线、相机、灯光或表情。不支持 PMD、球面贴图和 Toon 着色。
- 原生贴图支持 8 位 RGB/RGBA 非交错 PNG。JPEG、BMP、TGA 和其他受支持的图片格式需先运行 `python -m pip install -r toolchain/requirements.txt`。贴图最大 4096 × 4096，单张 PNG 上限 32 MiB，去重后合计最多 64 MiB。缺图时默认停止，勾选材质颜色回退或显式使用 `--fallback` 才会改用白色纹理和漫反射色。
- 界面上传合计最多 32 MiB。命令行输入合计最多 192 MiB。ZIP 支持未加密的存储或 Deflate 格式，最多 4096 项，仅在内存读取。单项解压后最多 64 MiB，全部相关素材合计 192 MiB。每个模型最多 12 万顶点、18 万三角面、2048 骨骼、256 材质。单个动作最多 6 万个骨骼关键帧，最大帧号 18000。角色合计 30 万个关键帧。网格 JSON 上限 64 MiB。
- 每个绑定记录使用内容摘要指向 `meshes/<sha256>.zip`。构建时核对摘要并生成 `assets/<modid>/factory_mesh/<角色ID>.json` 与 `textures/factory_mesh/<角色ID>/*.png`。这套格式需要随工程生成的 FactoryMesh 渲染器。它与 Blockbench、GeckoLib 导入流程相互独立。
- 模型和动作均在本机转换。请只使用有权处理的文件。若项目启用了 assets_manifest.json，请将绑定的 meshes 包路径、摘要、来源和许可列入清单。未声明许可的项目只能从工作台得到技术验证结果，分发前应另行核对授权。
