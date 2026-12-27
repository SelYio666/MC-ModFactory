# Windows 一键安装

目标是 Windows 10 或 11 x64。请从本项目正式版下载完整工作台 ZIP，对照发布页 SHA-256 文件校验后解压。安装只使用当前用户权限，保留其他版本和 Windows 环境设置。

## 第一次打开

1. 双击解压目录内的 **一键安装.cmd**。默认安装到 `%LOCALAPPDATA%\MC-ModFactory\3.0.0`。初次安装需联网，请预留数 GB 空间。安装器先检查 Python 3.11 或更新版本（64 位）及 x64 JDK 21，缺少时下载并校验私有运行环境。
2. 安装器检查工作台、原生库及 Gradle Wrapper，再运行 `factory.py setup --online` 安装构建所需依赖并执行日光薄荷 GameTest。这一步可能需要数分钟。测试通过后打开本地工作台。保留终端窗口，退出时点击工作台右上角的电源按钮。
3. 再次双击原安装包中的 **一键安装.cmd** 可打开同一安装目录。也可在资源管理器地址栏粘贴上面的安装路径，双击 **启动 MC-ModFactory.cmd**。需要命令行时使用 **启动 命令行.cmd**。

安装器只复制发布清单中的文件。初次安装使用临时目录，完成后移入新的版本目录。原目录的本机配置、构建缓存与自建项目均不会复制。要迁移项目，关闭工作台后将自己的完整项目目录复制到新版 `projects` 下，保留素材、`meshes` 和备份。不要覆盖同名项目。

工作台核心功能无需 AI。使用多 AI 功能还需单独安装 Node.js、配置本机 Foreman 并登录所需的 AI 服务。详见[多 AI 生产中心](PRODUCTION.md)。

## 其他安装方式

在解压目录打开 PowerShell。下列示例各自独立。

```powershell
# 已有 Python 3.11+，只离线安装工作台，无需 JDK
& '.\一键安装.cmd' -Offline -WorkbenchOnly

# 安装到新的目录，使用私有 Python 和 JDK，完成安装后不打开浏览器
& '.\一键安装.cmd' -Destination 'C:\MC-Tools\Factory-3.0.0' -PrivateRuntime -NoLaunch

# 从离线缓存取得两个官方 ZIP，跳过游戏依赖下载
& '.\一键安装.cmd' -CacheDirectory 'C:\MC-Tools\Downloads' -PrivateRuntime -Offline -NoLaunch
```

| 参数 | 用途 |
| --- | --- |
| `-Destination` | 指定要新建的独立本地目录。已有目录须含相同版本的安装标记。避免将目标放在解压目录内，尽量使用短路径。 |
| `-PrivateRuntime` | 跳过已有全局 Python 和 JDK，使用安装目录内的私有版本。保留先前的自定义 JDK 配置，如冲突请选择新的安装目录。 |
| `-CacheDirectory` | 指定可选的本地 ZIP 存放目录。文件名和校验值须与下表相符。 |
| `-Offline` | 禁止安装器下载，跳过 Gradle 和 NeoForge 联网初始化。缺少运行环境时会提示需要的文件。 |
| `-WorkbenchOnly` | 只配置 Python，跳过 JDK 和游戏依赖。可编辑、预览并生成源码。 |
| `-SkipSetup` | 配好 Python 和 JDK 后跳过游戏依赖初始化。 |
| `-NoLaunch` | 完成安装后退出，不启动服务或浏览器。 |

如跳过了游戏依赖初始化，可联网后再次运行安装器，或在已有 JDK 的工作台中选择「环境配置 → 联网初始化并测试」。`-Offline` 仅控制安装过程，之后在工作台使用 AI 或主动联网构建仍会连接相应服务。

## 下载与校验

安装包不包含 Python、JDK 或游戏资源。下列文件按需从官方站点获取，校验通过后才解压到本地 `.local`。使用离线缓存时把 ZIP 原样放进同一个文件夹。Gradle 9.2.1 的下载地址和 SHA-256 由仓库中的 Wrapper 配置固定，后续构建依赖由 Gradle 和 NeoForge 管理。

| 官方 ZIP | SHA-256 |
| --- | --- |
| [python-3.13.17-embed-amd64.zip](https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip) | `9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38` |
| [amazon-corretto-21.0.13.1.2-windows-x64-jdk.zip](https://corretto.aws/downloads/resources/21.0.13.1.2/amazon-corretto-21.0.13.1.2-windows-x64-jdk.zip) | `e91d8d38fe7af1e13ddde5c65d6c0cdd62d68fe091e9003464f5b45c422fb683` |

[Python 发布与校验信息](https://www.python.org/downloads/release/python-31317/) · [Corretto 21 官方下载信息](https://docs.aws.amazon.com/corretto/latest/corretto-21-ug/downloads-list.html)

## 重试与卸载

- 网络中断或下载校验失败时请检查网络与缓存。修复后重新运行安装器即可。校验失败的压缩包不会解压。首次配置失败时可以通过 `-WorkbenchOnly` 先使用编辑器。
- 重复安装保留项目和 `local.json`。安装标记与程序文件不一致时会停止，避免覆盖个人修改。已完成的 GameTest 有本地记录，重复打开会跳过首次初始化。若手动清理过依赖，请在工作台重新联网初始化。
- 嵌入式 Python 只用于此版本，不安装 pip。需要额外 Python 包时，可用已有的完整 Python 安装到另一目录。
- 卸载前先备份项目及需要的构建、插件与本地数据。关闭工作台和相关构建进程后，移除对应版本的独立安装目录即可。不要删除另一个版本或全局 Python、JDK。

其他系统或手动运行方式见 [README](README.md)。
