# V2.3 Beta 插件与资源制作指南

[日冕战技插件](examples/solstice.plugin.json)提供三贴图武器和生物、闪避、蓄力与大招。新增 sheets、persist、dodge、charge、ultimate。详见[进阶战技与贴图](ADVANCED.md)。

[棱光战技插件](examples/prism.plugin.json)演示带贴图的流光剑、棱翼与四条右键分支。新增 model.sheet、方块 faces 和武器 arts，字段说明见[战技与原图指南](ARTS.md)。含这些字段的插件需要 V1.8 或更新版本。

可选的 combo 字段支持 1–8 段主手动作。生物动画新增 positions、scales 轨道，骨骼可配置静态 rotation。含这些字段的插件需使用 V1.7 或更新版本。详见 [风铃剑阵](examples/windbell.plugin.json) 和 [导入与连招指南](INTERCHANGE.md)。

本版延续 API 1。武器可以额外包含 model 和 skill，生物可以包含带 clips 的 model。完整实例见 [星辉铸造所](examples/foundry.json)，格式与限制见 [模型和技能教程](MODELING.md)。基础模型和技能字段自 V1.6 起可用。

## 用示例插件创建武器

1. 在工作台切换到自己的项目，点左下角「插件管理」→「导入插件 JSON」，选择 [examples/aurora.json](examples/aurora.json)。
2. 在「极光远征」旁点「启用」，再点「极光战枪」。把攻击伤害改为 9，攻击速度改为 1.25。理论每秒伤害为二者的乘积，未计冷却、护甲、暴击、附魔和无敌时间。
3. 确认 ID，点「创建资源」。重复使用预设时工作台会为重复 ID 追加数字后缀。点「项目资源」旁的加号可继续新建护甲、生物或配方。
4. 点「检查项目」，再从右上角构建菜单选择「构建并测试」。将生成的 JAR 装入测试实例后，从创造模式标签页取出武器。若开启了指令，也可用 /give @s tealcraft:aurora_lance 获取，把 tealcraft 换成实际项目 ID。

## 插件如何生效

工作台读取 plugins/插件ID/plugin.json。导入会在工具目录里新建对应文件夹，供各项目使用。已有同名目录时拒绝覆盖。要并排安装另一个版本，请换用新的插件 ID。手工更新现有清单后点「重新扫描」，格式有误的插件会单独列出。

项目的 plugins 数组记录启用的插件 ID。省略时默认启用 armory、outfit、bestiary，空数组表示全部停用。插件只提供创建资源时的初始值。保存后完整配置写入项目。停用、更新或移除清单不会自动改变已有资源。把项目复制到另一台机器后，即使缺少插件，已有内容仍能检查、编辑和构建。

API 1 仅接受数据预设。加载器不执行插件指定的脚本或命令，不能注册新的 Java 行为、资源类别、UI 控件或构建钩子。插件 JSON 无须放入游戏 mods 目录。请另行核对第三方插件的内容许可。

## 编写自己的清单

使用 UTF-8 JSON，原始文件及导入后格式化的文件均不超过 256 KiB。拒绝重复字段、未知字段和重复的预设 ID。将下方示例保存为 frost.json 即可导入。

~~~json
{
  "api": 1,
  "id": "frost",
  "name": "霜原工坊",
  "version": "1.0.0",
  "presets": [
    {
      "group": "armor",
      "entry": {
        "id": "frost_boots",
        "name": "霜行靴",
        "slot": "boots",
        "material": "iron",
        "defense": 2,
        "toughness": 1,
        "resistance": 0.05,
        "durability": 320,
        "color": "#81DDF0"
      }
    }
  ]
}
~~~

插件 ID 长度 2–32，资源 ID 长度 1–48。使用小写英文字母开头，后续可用小写英文、数字、下划线。避开保留名称和系统设备名。插件 version 使用三段数字。可选 description 最长 200 字。每个插件可提供 1–80 个预设，允许混合三类资源。

每个 entry 必须有 id、name、color，可加 en 作为英文名。color 为 #RRGGBB。下表列出各组附加字段。在项目中直接编写资源时使用同样的规则。

| group | 字段及范围 |
|---|---|
| weapons | shape 为 sword、greatsword、spear、axe、scythe。damage 1–100，speed 0.1–8 次/秒，reach 1–8 格 |
| armor | slot 为 helmet、chestplate、leggings、boots。defense 整数 0–30，toughness 0–20，resistance 0–1 |
| weapons 和 armor 共用 | material 为 iron、gold、diamond、netherite。durability 整数 1–100000 |
| mobs | species 为 zombie、spider、cow。health 1–1024，speed 0.01–1，damage 0–100，defense 0–30。牛的 damage 必须为 0 |
| mobs 可选 | drop 填一个原版物品完整 ID 或本项目物品、方块、武器、护甲的短 ID。不可引用刷怪蛋。省略时不生成自定义掉落表 |

## 游戏内表现

- **武器**采用主手属性。伤害、速度、距离按基础玩家的最终值填写。战斧沿用斧类机制，其他四种沿用剑类机制。攻击距离作用于实体交互距离，不延长挖掘距离。可配置横扫、震荡或治疗。可以独立叠加左键连招及主手挥剑动画。未实现双手限制或投掷。
- **护甲**可配置四个槽位的独立属性。基础材质决定穿戴外观和修复材料。颜色和自定义 PNG 用于物品图标，不提供自定义穿戴模型或套装效果。
- **生物**默认沿用原型的模型和行为，指定 model 时改用自定义骨架与动作，工具按颜色生成皮肤及刷怪蛋图标。自定义 PNG 只替换刷怪蛋图标。配置 drop 后生成一次抽取、数量为一的掉落表，实际结果受游戏规则和原型行为影响。没有自然刷新配置。
- 实体和刷怪蛋在不同注册表使用同一个 ID。下面第一条指令召唤示例生物，第二条给予对应的刷怪蛋。

~~~text
/summon sunmint:slate_guard ~ ~ ~
/give @s sunmint:slate_guard 1
~~~

## 角色交换

插件 API 保持为 1。角色单独使用 .character.json，在[角色工作台](CHARACTERS.md)导入和导出。若绑定战技解锁节点，请同步提供对应的武器配置。
