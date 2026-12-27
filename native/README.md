# Bullet 3.26 · Windows x64

工作台已带本机构建的 `factorybullet.dll` 和 `factorybullet.sha256`。使用者无需安装编译器。只有带刚体或柔体且启用 Bullet 的工程才会写入 DLL。专服无需额外装库。客户端用游戏已有的 JNA 载入随模组生成的库，校验值写入 Java 模板。生成器会复核磁盘上的库，客户端在解压前再次校验。不要从未知模组提取并替换该文件或校验值。

## 开发者重建

在 Windows x64、Python 3.12 下，于工作区外的临时目录准备官方 [PyBullet 3.2.7 源码发行包](https://pypi.org/project/pybullet/3.2.7/#files) 与 [Zig 0.13.0](https://ziglang.org/download/)。本版使用该源码包的 src 目录，btGetVersion() 返回 326。归档 SHA-256 为 `042879db8d101ac7590dee475fc6aded508b85fe1273fdbbfde1d88bd200e14f`。工具链的 Python 分发包为 ziglang 0.13.0 Windows x86-64。

```powershell
python -B -X utf8 native/build.py ..\pybullet-3.2.7.tar.gz --zig C:\tools\zig\zig.exe --out ..\candidate.dll
python -B -X utf8 native/check_native.py ..\candidate.dll
python -B -X utf8 native/check_cloth.py ..\candidate.dll
python -B -X utf8 native/check_fast.py ..\candidate.dll
python -B -X utf8 native/check_complex.py ..\candidate.dll
```

先核对源码和运行结果，确认需要更换时才将候选文件放入 native 目录并用实际文件的 SHA-256 更新校验文件。重新执行 `python -B -X utf8 tools/check_motion.py`、示例构建、两个客户端和独立服验证。不同工具链构建出的 DLL 摘要可能不同。链接时不使用 Python 运行库，也不打包 PyBullet 的 Python 模块或素材。

## 高速运动与布料

每个 1/60 秒模拟步最多细分 4 次，冲量只施加一次。执行相对运动凸扫掠，球体与地形盒使用保守边界。除布料节点、长边中点和三角面中心外，V2.9 还根据细小碰撞体的轨迹补测三角面内部、边界和绳段。先用三角面与碰撞体中心构成的有向体积估算穿越时刻，再按重心坐标跟踪同一个布料点，对实际碰撞形状做扫掠。修正按可动节点的逆质量分配，限制锚点附近的位移放大，保留固定点、刚体锚点与碰撞屏蔽。

每个子步最多测试 4096 对刚体候选。每块布料每轮最多处理 200 万次常规候选，另设 20 万次细小碰撞体补测上限。快速旋转、剧烈折叠、布料之间、重复强制位移和超出预算的情况仍可能穿透。保守边界可能在墙角略早接触。

运行 `python -B -X utf8 native/check_complex.py --baseline ..\factorybullet-v28.dll` 可以用可信的旧构建对照随附 DLL。测试对 90 组偏心运动和折叠网格首次跨越 238 个细地形盒要求零漏点。另有一项极限测试连续 8 帧把同一块布强制拉到障碍物另一侧，每帧统计原三角面未能在地形盒中心前方拦住的点数，上限为总数的 1/8。本次 Windows x64 构建第 8 帧普通网格为 23/238，分簇网格为 17/238。该指标只测指定采样点，不代表整块布无穿透。

## 接口与坐标

- Bridge.cpp 公开窄 C 接口。每位玩家一个 btSoftRigidDynamicsWorld，刚体、地形和柔体在同一个世界中交互。Java 与 C++ 端使用单精度物理坐标和 XYZW 四元数。原点用双精度锚定在玩家附近，转向只改变目标与显示坐标，不旋转地形。
- 步进频率 60 Hz。刚体采用连续碰撞检测的内接球，接触与摩擦由 Bullet 求解。动画驱动体在子步间插值，混合模式固定平移并接受旋转。局部冲量使用刚体朝向，全局冲量跟随模型转向。Joints.hpp 映射 0–5 六类关节，角度在弧度域内约束，弹簧用 Spring2 的步长保护。
- Cloth.hpp 构建柔体拓扑。开放网格不强制保持体积。簇上限 128，弯曲约束数量有上限，速度、漂移、簇迭代最多各 8 次，位置迭代为 2–16 次。未分簇时使用节点间距修正；自碰撞不保证避免所有高速穿透。钉点以当前蒙皮位置绘制，下一步模拟使用上次提交的钉点。
- 游戏内按玩家当前方块采集横向 7×7、纵向 6 格的已加载碰撞形状。相邻的同截面矩形盒合并，最多提交 256 盒。台阶、楼梯和非完整方块来自游戏的碰撞盒。玩家与实体碰撞箱、移动和伤害判定保持不变。
- 代码位于 native、templates/FactoryBullet.java、FactoryGround.java、FactoryTerrain.java、FactorySoft.java 与 FactoryDynamics.java。第三方声明见 [THIRD_PARTY](../THIRD_PARTY.md)。
