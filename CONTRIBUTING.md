# 参与开发

推荐 Python 3.11+。核心功能没有 pip 依赖。只在测试实例中加载自行检查过的模组和构建脚本。

| 位置 | 分工 |
|---|---|
| core/wizard.py、ui/wizard.* | 新建项目、模板校验与向导 |
| core/autopilot.py、ui/autopilot.js | 自动批次状态、授权与构建核验 |
| 一键安装.cmd、tools/install.ps1 | Windows 当前用户安装、运行环境、首次测试 |
| workbench.py、core/studio.py、ui | 本机工作台、项目写入、后台任务和图形界面 |
| core/ai_studio.py、core/foreman.py | 工单、入口探测、受控提交、取回和会话级自动诊断 |
| core/ai_inputs.py、core/ai_roles.py、core/ai_motion.py、core/ai_gear.py、core/ai_logs.py | 生成约束、校验、模型动作和日志筛选 |
| ui/ai.js、ui/ai.css、tests/test_ai*.py | [AI 助手](AI.md)、模拟接口和离线测试 |
| factory.py | 命令行、中文菜单、项目维护 |
| core/extensions.py、plugins、examples | 插件 API、内置预设与示例，详见 [插件指南](PLUGINS.md) |
| core/interchange.py、ui/combat.js、templates/FactoryCombo.java | 外部格式转换、挥剑编辑与服务端连招，详见 [导入与连招指南](INTERCHANGE.md) |
| ui/relay.js、templates/FactoryRelay.java、templates/FactoryAvatar.java、tests/test_relay.py | [玩家模型和连携](RELAY.md)、角色能量与冷却、入场攻击和第三人称骨架 |
| core/roles.py、ui/hero.js、ui/hero.css | 角色、技能树、动作和 HUD 编辑，见[角色工作台](CHARACTERS.md) |
| templates/FactoryRoles.java、FactoryRoleClient.java、FactorySkinMixin.java、FactoryPoseMixin.java | 角色进度与同步、换人、学习、玩家外观和动作 |
| tests/test_roles.py、templates/FactorySmokeRoles.java | 角色配置、生成与游戏内验收 |
| core/sheets.py、ui/actions.js | 多贴图匹配、PNG 图集与进阶战技编辑器，见 [进阶指南](ADVANCED.md) |
| templates/FactoryActions.java、templates/FactoryKeys.java、templates/FactorySmokeActions.java | 按键、服务端施放、玩家数据和模拟玩家验收 |
| core/uv.py、core/arts.py、ui/arts.js | 单图 UV、能量与分支校验、战技界面，见 [战技指南](ARTS.md) |
| templates/FactoryArts.java、templates/FactorySmokeArts.java | 服务端技能选择、粒子、能量与测试 |
| core/models.py、ui/studio.js、ui/viewport.js | 立体模型校验、技能、时间轴和三维预览，见 [制作指南](MODELING.md) |
| core/pixels.py、core/textures.py | 图标、皮肤生成和 PNG 校验 |
| core/schema.py | 配置与配方检查 |
| core/neoforge.py、templates | Java、资源和分批 GameTest 生成 |
| core/plan.py | 工单依赖、确定性顺序与指纹 |
| core/toolchain.py、core/build.py | JDK、Gradle、构建与结果核验 |
| tools | 批量回归测试、白名单打包 |

## 提交改动

1. 提供一个最小复现项目，说明工具、Java 与游戏版本。
2. 对功能或缺陷增加测试。修改模板时验证生成后的工程。修改打包范围时审查 tools/release-files.txt。
3. 运行下列命令。确认可以联网并已安装 JDK 21 后再运行后两条。
4. 说明改动、验证结果、尚未覆盖的情况和第三方材料来源。不要提交用户工程、凭据、私有日志、游戏缓存或本机绝对路径。

```sh
python -B -X utf8 -m unittest discover -s tests -v
# Node.js 20+ 用于预览数学与光栅化测试，运行工作台无需安装
node --test tests/ik.test.js tests/skin.test.js tests/renderer.test.js
python -B -X utf8 tools/package.py --check
python -B -X utf8 tools/stress.py --generate-only
python -B -X utf8 factory.py setup --online
python -B -X utf8 tools/stress.py
```

代码贡献沿用根目录 MIT 许可。模板、图案和示例应能合法再分发。不得把第三方项目的私有数据放入测试。

## 自动检查

工作流为 Windows 与 Ubuntu 上的 Python 3.11、3.12、3.13 配置单元测试和源码生成。完整 NeoForge 构建与千条 GameTest 需要手动触发工作流。工作流只读仓库内容，没有发布步骤。
