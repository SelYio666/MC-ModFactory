# 星芽跨电脑联机验收包 · V2.7

目标为两台授权电脑、两个不同的正版登录身份和一个独立专服进程。A 可同时承担专服和客户端。要实测原生物理，两端均使用 Windows x64，检查客户端日志是否出现 Bullet 3.26 active，并在半砖、楼梯和墙边观察围巾与挂坠。其他系统可验证 Java 后备模式。两端使用 Java 21、Minecraft Java 1.21.1、NeoForge 21.1.268。只在双方同意的私有局域网操作。此包不包含游戏、启动器、Java、安装器、账号、测试探针、世界或服务器许可记录。源码目录中的脚本需要和交付包里的 mods、SHA256SUMS.txt 配套。

## 准备

1. 两边将压缩包解压到独立目录，在该目录打开 PowerShell。核对包外的 SHA-256，阅读脚本后运行 `.\Check-Run.ps1`。如果命令行的 Java 不是 21，可以在两个脚本后附加 `-Java 'C:\JDK21\bin\java.exe'`。记录的是传入脚本的 Java，请另外核对启动器和 run.bat 的运行时。
2. 两台机器各创建单独的客户端实例，不共用存档。使用 [NeoForge 21.1.268 安装器](https://maven.neoforged.net/releases/net/neoforged/neoforge/21.1.268/neoforge-21.1.268-installer.jar) 安装相应版本，把同一个 `mods/sunmint-2.7.0.jar` 放进各自实例的 mods。不要混入同 ID 旧版。
3. 专服端将示例地址改成本机实际私有 IPv4，安装器路径指向自己下载的文件，目标目录须尚不存在。先加 `-CheckOnly` 只校验，再移除该参数联网安装。仅在新目录写入配置和模组，不启动、不改防火墙。也可以手动安装专服并核对配置。

```powershell
.\Prepare-Server.ps1 -Installer ..\neoforge-21.1.268-installer.jar -ServerDir ..\Star27-Server -LanIP 192.168.1.23 -CheckOnly
.\Prepare-Server.ps1 -Installer ..\neoforge-21.1.268-installer.jar -ServerDir ..\Star27-Server -LanIP 192.168.1.23
```

4. 在新服目录先核对 server.properties 中的私网地址、端口 25565、online-mode=true、white-list=true 和关闭远程管理等设置。由服务器管理员自行阅读 [Minecraft EULA](https://aka.ms/MinecraftEULA)，运行 `.\run.bat nogui`，依据提示自行决定是否接受并完成新服设置。不能复用其他测试服的同意记录。不要开放公网端口。
5. 服务器显示 Done 后，在控制台分别执行 `whitelist add 玩家名`。A 与 B 用专服的局域网地址和端口加入。若无法连通，核对私网配置与本地授权规则，不要关闭防火墙或在线验证。

## 验收与留证

- [ ] 记录同一测试时段、设备代号 A 和 B。由操作人员核实是两台实体设备。服务器控制台输入 `list`，确认两人同时在线。
- [ ] 双方按 Y 切换到潮汐剑士，用 F5 查看自己和对方。录下至少两个三秒循环，对照睁眼、眨眼、右手动作、胸前挂坠与背后围巾。
- [ ] A 站定，B 走动、跳跃、转身，再交换角色。检查围巾跟随、落地稳定、双方姿势互不干扰、模型无异常拉伸。模拟由每个客户端独立计算，动态细节无需逐帧一致。
- [ ] B 断开后以同一账号重连，确认保留角色且 A 能重新看见 B。再次执行 `list` 并截取两边视角。退出客户端，在专服控制台执行 `stop`。
- [ ] 在对应机器上的解压包目录执行下列命令，实例路径改为实际目录。保留三个报告及经过隐私检查的截图。报告路径须为新文件。

```powershell
.\Check-Run.ps1 -Role Server -Instance ..\Star27-Server -Report server.json
.\Check-Run.ps1 -Role A -Instance ..\Star27-A -Report A.json
.\Check-Run.ps1 -Role B -Instance ..\Star27-B -Report B.json
```

脚本只读取本机指定目录的模组和 logs/latest.log，可用 `-LogFile` 指定本次留存的普通 .log。不会联网或上传日志。检查三份模组摘要相同，专服 dedicatedReady 为 true，peakPlayers 至少为 2，rejoins 至少为 1。客户端重启会轮转日志，最后一次连接可能只留下单次记录。日志语言、格式或启动器差异可能造成漏检。若 errorLines 非零请在本地逐项排查。报告不记录设备名、用户名、IP 或原始日志，也不能独立证明跨电脑、动作可见性和身份验证结果。缺少上述人工核实须标记待测。

## 使用范围

仅包含本项目的原创星芽演示及校验工具。请同时保留 LICENSE。非 Minecraft 官方产品。
