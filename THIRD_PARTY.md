# 第三方材料与生成内容

**本工具为非官方项目。未获 Mojang 或 Microsoft 批准，与两者无关联。**

| 范围 | 来源与处理 |
|---|---|
| Python 工具、项目模板的原创部分、sunmint 示例、内置插件、极光远征、星辉铸造所、风铃剑阵、棱光战技、棱翼、日冕战技、流焰翼与三段连招示例、默认像素图案、方块模型和旋转关键帧 | MC-ModFactory contributors，见 [MIT](LICENSE)。V1.1 使用 Python 标准库 graphlib 重新实现工单排序。包内没有旧项目的工单、模型答卷或 RPG 工程。 |
| NeoForge 工程模板 | 参考本地 NeoForged MDK。随包保留 [原模板的 MIT 许可](licenses/NeoForged-MDK.txt)，生成工程和 JAR 同时带有该声明。 |
| Gradle Wrapper | 由 Gradle 9.2.1 的 wrapper 任务生成。分发配置增加 SHA-256 和下载超时设置，参见 [Gradle 许可](licenses/Gradle-LICENSE.txt)、[NOTICE](licenses/Gradle-NOTICE.txt) 与 [官方校验值](https://gradle.org/release-checksums/)。 |
| JDK、Gradle 发行包、NeoForge、Minecraft | 由用户在本机配置或按需下载。源码 ZIP 不含游戏客户端、服务端、游戏美术、完整游戏注册表或开发缓存。 |

## 用户生成的模组

新项目的 license 字段是模组元数据。工具默认填入 All Rights Reserved。选择其他许可时，请按该许可提供所需的文本与署名。工具的 MIT 许可只覆盖工具作者提供的内容。用户对自己创作的代码和素材自行决定许可。引用第三方内容时，另行核实其授权。请保留导出工程的 licenses 目录和模组资源内 META-INF/licenses 中适用的声明。

分享时请遵守 [Minecraft EULA](https://www.minecraft.net/en-us/eula) 与 [Minecraft 使用指南](https://www.minecraft.net/en-us/usage-guidelines)。发布页面需注明项目维护者及有效联系渠道，并明确说明与 Mojang、Microsoft 的关系。

## V2.7 外部服务与示例

星芽演示由本仓库的 core/starbud.py 在内存中生成，按仓库 MIT 许可提供。网格转换可以使用本机安装的 Pillow 将 JPEG、BMP、TGA 等贴图转为 PNG。用户导入的模型、动作、贴图分别遵循原授权。

本版提供 Foreman 适配代码。Node.js、Foreman、各家客户端、登录配置和运行历史均由使用者在本机独立管理。使用前请确认各服务的数据和费用条款。松风林地示例包含经复核的 AI 辅助生成配置和本项目的原创模型。工作台中的部分模块经过多个 AI 协作编写、整合和自动化测试。分发自己的模组前请核对输入素材与服务条款。

## V2.1 模型素材

mariner.model.json 与潮汐剑士新增骨骼和动作由本项目制作。导入的模型、动画与贴图会进入角色文件和构建产物，分享时请同时检查这些资源的授权。参考项目的原作素材未加入分发包。

## V2.0 角色素材

潮汐剑士与余烬守卫使用本项目的程序化皮肤与自编动作。参考工程的角色、模型、贴图与动作文件未随项目分发。自定义皮肤会进入导出的角色文件和生成的模组，分享前请核对素材授权。

## Bullet 与原生运行库

- Windows x64 的原生库使用 [Bullet](https://github.com/bulletphysics/bullet3) 的 PyBullet 3.2.7 源码包中的核心 C++ 源码，保留 [Bullet 声明](licenses/Bullet.txt)。原生库随使用该引擎的模组打包，MC-ModFactory 的 MIT 声明不改变第三方材料的许可。
- 编译工具为 Zig 0.13.0。保留 [libc++](licenses/libcxx.txt)、[libc++abi](licenses/libcxxabi.txt)、[libunwind](licenses/libunwind.txt) 和 [MinGW](licenses/mingw.txt) 的随附文件。JNA 由目标游戏环境提供。工作台未打包 Zig、JNA 或 Minecraft 安装文件。
- 构建方式、源码包校验值和测试命令见[原生适配层](native/README.md)。

## MC-Factory Toolchain

本地集成自 mc-factory-toolchain 提交 b4c4508，按 [原 MIT 许可](toolchain/LICENSE) 保留声明。独立 CLI 的 jsonschema 和 Pillow 按需安装，未打包第三方 Python 运行库。工具链的原示例批次、素材及交接记录不随本版源码 ZIP 分发。
