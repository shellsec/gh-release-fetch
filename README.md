**语言 / Language:** 中文 | [English](README.en.md)

# GH Release Fetch

GH Release Fetch 是按平台浏览和下载软件的工具，支持 GitHub Release、直链、源码仓库和 Chrome 扩展。Windows 桌面版只需一个 EXE，内置清单和运行环境。

## Windows 桌面版

顶部「检查程序更新」检查 EXE 新版。确认下载后，程序会校验文件并等待下载队列空闲，再替换并重启。

![GH Release Fetch Windows 主界面](docs/images/windows-main.png)

![加速链接转换与二维码识别](docs/images/windows-link-tools.png)

- 双击 `GHReleaseFetch.exe` 即可使用，无需另装 Python。
- 在菜单选择 **语言 → 简体中文** 或 **Language → English**。偏好会保存。下载或后台任务进行中、或有其他窗口打开时，重启后生效。
- **平台目录**支持分类浏览、搜索和勾选批量下载。**链接加速下载**支持 GitHub 仓库、发布附件、直链和 Chrome 商店链接或 ID。GitHub 下载可自动测速选线路，服务器支持时可使用多线程和断点续传。
- **平台目录 → 工具盒**内置本地视频制作、OPC 从调研到发布、Windows 换机装机三套模板。按步骤勾选后可批量下载软件、打开官方页面或复制 Skill 安装指令。工具盒使用当前在线或内置清单。
- **我的清单**管理个人和自定义条目。「一键识别导入」可从粘贴的文字提取链接，预览后入库。**下载历史**支持重下原附件或获取最新版，具体取决于来源。
- 下载完成后可在队列右键直接打开文件或打开所在目录。清空队列、清理下载文件和清空日志各有独立入口。
- 首次启动和之后每隔七天后台检查目录更新，也可点「在线更新清单」。设置、个人清单、队列、历史、日志和目录缓存保存在 `%LOCALAPPDATA%\GHReleaseFetch`。
- 发布在线清单时，`python tools/pack_catalog_update.py` 从 BoleSync 同步独立 NRO 的条目和分类，按上游仓库合并并保留已有 ID。Switch 的多文件整包、系统组件和固件由本项目维护。构建离线时可用 `--bolesync-snapshot` 指定已保存的目录快照。
- 英文适用于桌面控件和对话框。软件目录简介、上游报错和已有日志保留原文。


## 选版本、选附件与检查空间

1. **工具 → 本机硬件与模型选型** 可查看系统架构、CPU、内存、每张显卡及下载盘可用空间。检测在本机完成，按需打开清单中的推理工具和选型页面。多张显卡分别估算，统一内存只算一次。显存不足整档时采用较低一档。模型能否运行还取决于量化方式、上下文和推理引擎。
2. 在 **平台目录**、**链接加速下载** 和 **我的关注** 预览 GitHub 附件。列表标出平台、架构、安装包或便携版和大小。单选后可勾选「记住此附件偏好」再加入队列，按仓库、发布标签前缀、目标平台和架构保存在本机。点击「忘记偏好」即可移除。预览推荐可改选，批量下载仍遵循清单规则。
3. 点击「历史版本」，或在目录、关注和下载历史中右键选择该入口。默认看正式版，关注项目沿用其预发布设置。双击版本查看附件，再选择文件入队。切换版本不会更改关注的已读状态。每页按需加载，筛选后可能出现空页。
4. 预览按顺序估算所选文件的空间峰值。下载前根据实际连接数、可续传字节和合并空间复核，单连接直接移动已校验的分片。空间不足时暂停，释放空间后点「继续 / 重试」。大小未知的流在写入过程中检查，ZIP 解压前再核对展开所需空间。
5. 已有文件通过官方 SHA-256 校验后可直接复用。无上游哈希时，需同一地址的强 ETag 与长度一致，并重新核对本地保存的 SHA-256。仅同名的文件会保留并另存新文件。在队列右键「任务诊断」查看原因，需要另一份时对已完成文件点「重新下载副本」。

## 软件导航网站

新增独立的 [`website/`](website/README.md)：按平台、用途与场景浏览精选工具，支持搜索、官方获取入口及静态页面 SEO。与本地下载器共用软件清单，可部署 GitHub Pages 并绑定子域名。

本地预览：`python -m website.build`，再运行 `python -m http.server 8080 --bind 127.0.0.1 --directory dist/site`。

## Agent Skills 与一人公司（OPC）

在桌面端「平台目录」或在线软件导航中打开 **Agent Skills**，可以按工作场景浏览，也可以搜索仓库名、子技能名和中文别名。适合按手头任务选用技能，例如验证一个产品点子、运营内容渠道，或把一次客户交付沉淀成可复用流程。

| 工作环节 | 分类与典型任务 |
| --- | --- |
| 找方向 | **调研与数据分析** · 做用户访谈、竞品调研，验证需求 |
| 做产品 | **开发与测试** · 梳理需求、做原型、实现功能、测试和上线 |
| 做内容 | **写作与视觉创作**、**视频与自媒体** · 写文案、做配图、剪视频、准备发布素材 |
| 做增长 | **增长与运营** · 做 SEO / GEO / AEO、渠道运营、售前咨询、转化和留存 |
| 做交付 | **办公与知识管理** · 客户接入、交付验收、售后客服、知识库和 SOP |
| 做复盘 | **增长与运营**、**调研与数据分析** · 看渠道归因、漏斗和实验结果，决定下一轮优先事项 |

例如，独立开发者可以先调研竞品，做出可用原型，再准备发布视频和搜索内容。拿到客户后，整理接入与验收清单，把常见售后问题写进知识库，最后用渠道和漏斗数据决定下一轮改什么。**发现技能**可在任一环节用来查找技能或合集。安装方式、依赖以及支持的 Agent 以项目说明为准。

## 本地 MCP

`hardware_info` 返回本机硬件和下载盘可用空间。用 `release_versions` 分页查版本，传 `channel` 可按标签前缀筛选，传 `prereleases=true` 可包含预发布版。将选中的 `tag` 和 `repository` 交给 `release_assets` 查看建议及附件。`download_space` 接受 `size_bytes` 或公开文件 `url`，`download_exists` 按 `url` 检查目标目录。检查和下载请使用相同的 `platform`。确认后用 `download` 提交 `repository`、`tag` 和准确的 `asset_name`。只有明确需要时才传 `remember_preference=true` 或 `force_download=true`。只读查询不会发起下载。

`catalog_search` 传入 `page`（从 1 开始）或 `page_size`（1～100）可查看去重结果、适用平台、总数和是否还有下一页。不传分页参数时仍返回最多 40 条的列表。

用 `model_search` 按关键词查模型，`provider` 默认 `huggingface`，魔搭填 `modelscope`。再用同一来源和 `model_id`（作者/模型名）调用 `model_files`，可用 `filter` 筛选 GGUF 等文件。量化标记从文件名推断。核对大小、确认所选文件后，将文件链接传给 `download`，沿用桌面下载队列和原有暂停、续传、状态查询。Hugging Face 搜索最多浏览前 1000 项。`convert_link` 和 `download` 默认将公开 Hugging Face 文件转往 hf-mirror.com，设置 `model_route=direct` 可直连官方。魔搭走官方直连。仅提交公开文件链接，请勿携带凭据或签名参数。

### 批量转换和模型文件选择

在「加速链接转换 → 批量转换」粘贴文章或多个链接，每批最多处理 100 个不同的公开链接。GitHub 文件页自动转 Raw 直链。可复制全部结果，也可选中文件加入下载队列。双击仓库先预览附件或模型文件。在原链接栏粘贴 Hugging Face 或魔搭仓库地址后，点击「选择文件」，按路径筛选，核对量化和大小，用 Ctrl 或 Shift 多选。只下载选中的文件，魔搭使用官方直连。

MCP 用 `extract_links` 单独提取，或调用 `convert_links` 传入 `text` 或 `urls` 批量转换。遇到 `model_repo`，将 `direct_url` 作为 `url` 传给 `model_files`。GitHub 仓库页先选发布附件。确认文件后，将文件地址（批量结果用 `direct_url`）每次最多 30 条交给 `download`。转换本身不会启动下载。

在「工具 → 本地 MCP」点「复制安装指令」。同机连接使用当前单 EXE 和 `--mcp-stdio`。另一台电脑连接时，开启局域网访问并应用，再选局域网 IP 复制 HTTP 指令。指令包含令牌，请妥善保管。

## 下载与加速下载

Windows 桌面版 **20270102.1** · [版本说明](https://github.com/shellsec/gh-release-fetch/releases/tag/20270102.1)

MCP 支持清单去重分页、Hugging Face 与魔搭模型搜索、文件预览和加速下载。

| 运行平台 | GitHub 原始下载 | ghfast.top | cors.isteed.cc | gh.monlor.com | gh-proxy.com |
| --- | --- | --- | --- | --- | --- |
| Windows x64 | [EXE](https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/GHReleaseFetch.exe) · [ZIP](https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/gh-release-fetch-windows-20270102.1.zip) · [SHA-256](https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/SHA256SUMS-20270102.1.txt) | [EXE](https://ghfast.top/https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/GHReleaseFetch.exe) · [ZIP](https://ghfast.top/https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/gh-release-fetch-windows-20270102.1.zip) | [EXE](https://cors.isteed.cc/https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/GHReleaseFetch.exe) · [ZIP](https://cors.isteed.cc/https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/gh-release-fetch-windows-20270102.1.zip) | [EXE](https://gh.monlor.com/https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/GHReleaseFetch.exe) · [ZIP](https://gh.monlor.com/https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/gh-release-fetch-windows-20270102.1.zip) | [EXE](https://gh-proxy.com/https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/GHReleaseFetch.exe) · [ZIP](https://gh-proxy.com/https://github.com/shellsec/gh-release-fetch/releases/download/20270102.1/gh-release-fetch-windows-20270102.1.zip) |
| macOS ARM64 / Apple Silicon | [tar.gz](https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-macos-arm64.tar.gz) | [tar.gz](https://ghfast.top/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-macos-arm64.tar.gz) | [tar.gz](https://cors.isteed.cc/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-macos-arm64.tar.gz) | [tar.gz](https://gh.monlor.com/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-macos-arm64.tar.gz) | [tar.gz](https://gh-proxy.com/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-macos-arm64.tar.gz) |
| Linux x86_64 | [tar.gz](https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-linux-x86_64.tar.gz) | [tar.gz](https://ghfast.top/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-linux-x86_64.tar.gz) | [tar.gz](https://cors.isteed.cc/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-linux-x86_64.tar.gz) | [tar.gz](https://gh.monlor.com/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-linux-x86_64.tar.gz) | [tar.gz](https://gh-proxy.com/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-linux-x86_64.tar.gz) |
| Linux ARM64 | [tar.gz](https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-linux-arm64.tar.gz) | [tar.gz](https://ghfast.top/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-linux-arm64.tar.gz) | [tar.gz](https://cors.isteed.cc/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-linux-arm64.tar.gz) | [tar.gz](https://gh.monlor.com/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-linux-arm64.tar.gz) | [tar.gz](https://gh-proxy.com/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/gh-release-fetch-6bd1991-linux-arm64.tar.gz) |
| macOS / Linux SHA256SUMS | [校验文件](https://github.com/shellsec/gh-release-fetch/releases/download/20261028/SHA256SUMS) | — | — | — | [校验文件](https://gh-proxy.com/https://github.com/shellsec/gh-release-fetch/releases/download/20261028/SHA256SUMS) |

macOS 和 Linux 安装包基于 `6bd1991`，自带运行环境，无需另装 Python。加速入口不可用时，请使用原始下载。macOS 包未签名或公证；Linux 需要 glibc，不适用于 Alpine/musl，尚未实机验证。具体测试范围见版本说明。

## 快速开始

1. 下载适合**运行这套工具的电脑**的安装包，完整解压，保留包内清单和数据目录。
2. Windows 双击 `GHReleaseFetch.exe`。使用源码目录里的旧批处理入口时，可运行 `lookup_app.bat`。macOS/Linux 在解压目录执行 `./lookup_app`。
3. 选择要搜索的平台，输入软件名或关键词。回车默认 Windows，最后一项可搜索全部清单。
4. 选择结果序号，再选择下载、加入更新列表或启用。

| 操作 | 用途 |
| --- | --- |
| 1：仅下载一次 | 获取所选软件，无合适安装包时打开页面 |
| 2 或回车：加入并下载 | 保存可下载条目到更新列表，并立即下载 |
| 3：只加入 | 保存到更新列表，稍后统一下载 |
| 4：启用 | 设置 `enabled=true`，参与对应清单的批量处理 |
| 5：打开页面 | 打开官网或 GitHub Releases 页面 |

多选可输入 `1,3`，`a` 选全部，回车跳过。部分条目提供官网、商店或发布页入口，无法直接下载安装包。跨平台下载不会让目标软件在当前电脑上运行。

### 仓库下载（菜单 15）

同一入口也接受 Chrome 网上应用店扩展详情链接或 32 位扩展 ID。可打开商店安装，也可从 Google 下载原版 `.crx`，默认保存到 `extension_downloads/`。Google 支持分段时使用多连接，续传使用同一扩展 ID、保存路径和连接数。

菜单 15 输入 `V` 可按用途浏览 GitHub 开源 Chrome 扩展或 Chrome 商店扩展。GitHub 条目可获取发布包、源码 ZIP 或 Git 克隆，商店条目可下载原版 CRX。普通 GitHub 仓库仍可在菜单 15 直接输入地址。

网页批量下载时，Windows 双击 `open_catalog.bat`，macOS 和 Linux 运行 `python lookup_app.py --serve-catalog`。保持启动窗口开启，在网页勾选多个条目并点击「批量下载」。附件保存到 `catalog_downloads/` 下对应的平台目录，Chrome 扩展保存到 `catalog_downloads/chrome/`。标为「加入清单（打开页面）」的条目会打开官方页面。直接打开静态 `catalog.html` 时可复制清单到菜单 15。

`python lookup_app.py --repository cnjifjpddelmedmihgijeibhnjfabmlf --no-prompt --threads 4`

输入 `owner/repo` 或 GitHub 地址，在同一入口选择发布包、源码 ZIP、Git 克隆。支持指定分支 / 标签 / 提交，个人更新清单顺延到 16。

ZIP / 附件下载提供 8 条候选线路自动测速、手动选线、最多 8 连接、强 ETag 断点续传和失败换线。不支持分段时自动单连接；换线重新下载，避免分片混拼。源码 ZIP 固定 commit 并检查压缩包完整性，可安全解压；Release 有官方 SHA256 时核对摘要。Git 支持完整 / 浅历史、子模块和 LFS，使用官方远程。

```text
python lookup_app.py --repository owner/repo
python lookup_app.py --repository owner/repo --repo-kind source --ref main --extract --no-prompt
python lookup_app.py --repository owner/repo --repo-kind git --shallow --no-prompt
```

仓库输入处按 `h` 查看任务、继续 ZIP 下载、获取最新快照或安全更新 Git（只允许无本地改动且来源一致的工作区，采用 `--ff-only`）。完成后可打开目录、编辑器、终端或 README。默认下载至 `repository_downloads/`；已有目标拒绝覆盖。源码快照不包含 Git 历史、子模块及 LFS 实际内容。更多参数和续传条件见 [中文说明](README.zh-CN.md#仓库下载菜单-15)。

### 实际操作示例

以 Windows 搜索 UniClipboard 为例，输入部分名称也能匹配。以下省略完整时间戳、网络探测和下载地址，仅展示操作过程；版本号和结果数量以实际运行为准。

```text
用法: lookup_app [选项与关键词...]
示例: lookup_app drawio
      lookup_mobile.bat termux
      lookup_ios.bat 微信
直接下载: lookup_app -y --download drawio
打开页面: lookup_app chatbox --open

搜哪个清单?
  1 Windows       2 macOS          3 Linux
  4 Android       5 Android TV     6 iOS App Store
  7 Switch        8 PS4            9 PS5
 10 Vita         11 Xbox          12 Linux掌机
 13 自定义清单   14 搜全部清单
 15 仓库与 Chrome 扩展下载  16 个人更新清单
 17 软件资讯搜索  18 游戏页面搜索
请选择 (1-18，回车=Windows，q=退出): 1
请输入关键词（回车=返回清单）: unicli

共 2 条匹配：
[1] windows  id=uniclipboard      enabled=否  [可下载]
    简介: UniClipboard（跨平台剪贴板同步与管理，Rust + Tauri）
[2] windows  id=uniclipboard_cli  enabled=否  [可下载]
    简介: UniClipboard CLI（Windows x64 zip）

请选择要操作的条目：
  输入序号（如 1 或 1,3）| a=全部 | b/回车=返回 | q=退出
> 1

请选择操作：
  1 = 立刻下载（无安装包则打开页面；不修改 enabled）
  2 = 加入更新列表并立刻下载
  3 = 加入更新列表 saved_apps_<平台>.json
  4 = 设为 enabled=true
  5 = 打开页面（官网 / GitHub Releases）
  回车 = 加入并下载    b = 返回    q = 退出
> 1

[下载] 平台 windows：uniclipboard
找到最新版本: v1.5.0
下载进度: 100.0% (25.1/25.1 MiB)
安装包已下载: <程序目录>/windows/UniClipboard_1.5.0_x64-setup.exe
安装程序已启动
```

菜单 1–12 选定平台后，在关键词提示输入 `V` 可以按分类浏览。输入多个序号（如 `1,3,5`）或 `a` 全选当前分类，附件保存到 `catalog_downloads/`，页面条目会打开官方入口。

此示例条目配置了 `run_installer`，所以下载后启动安装程序；其它条目是否启动取决于各自配置。操作 1 不修改 `enabled`，即使结果显示“未启用”也能直接下载。

## 按平台搜索

工具的运行平台是 Windows、macOS、Linux；**清单平台**是要查找的软件或设备类型，两者可以不同。

| 菜单分类 | 清单目录 | 命令行平台值 |
| --- | --- | --- |
| Windows | `apps/windows/` | `windows` |
| macOS | `apps/darwin/` | `darwin` |
| Linux | `apps/linux/` | `linux` |
| Android | `apps-mobile/` | `android` |
| Android TV | `apps-tv/` | `android_tv` |
| iOS App Store | `apps-mobile/` | `ios` |
| Switch | `apps-switch/` | `switch` |
| PS4 | `apps-ps4/` | `ps4` |
| PS5 | `apps-ps5/` | `ps5` |
| Vita | `apps-vita/` | `vita` |
| Xbox | `apps-xbox/` | `xbox` |
| Linux 掌机 | `apps-handheld/` | `linux_handheld` |
| 自定义清单 | `apps-custom/` | 通过 `--custom` 管理 |
| 搜全部清单 | 上述平台及自定义清单 | `--all-catalogs` |

Windows 示例：

```bat
lookup_app.bat drawio
lookup_mobile.bat termux
lookup_app.bat --apps-dir apps-tv --platform android_tv 洛雪
lookup_app.bat --apps-dir apps-handheld --platform linux_handheld proton
lookup_app.bat --all-catalogs music
```

macOS/Linux 使用 `./lookup_app` 替换示例中的 `lookup_app.bat`。带关键词时可显式指定平台；无参数运行可从菜单选择。主机和掌机条目的固件、架构及安装要求以项目说明为准。

浏览清单：[桌面](CATALOG.md) · [移动端](CATALOG.mobile.md) · [Switch](CATALOG.switch.md) · [PS5](CATALOG.ps5.md) · [分类展示页](catalog.html)。

## 自定义清单

主菜单选择「自定义清单」，或运行 `lookup_app.bat --custom`（macOS/Linux：`./lookup_app --custom`）。

添加流程：**输入来源 → 识别附件 → 选择平台/架构/包类型 → 预览 → 仅保存或保存并下载**。

支持 `owner/repo`、GitHub 仓库或 Release 地址、HTTP(S) 下载直链，也可输入软件名查找候选项目。同一项目可选择多个附件；普通 APK 需确认 Android 手机或 Android TV，无法判断的压缩包需手动选择平台。

- GitHub 条目按所选附件规则跟随最新稳定 Release；命名变化时需重新识别附件。
- 普通直链按固定链接保存，不自动判断新版本。添加操作不会自动运行安装包。
- 支持搜索、修改名称/分类、重新识别、删除、批量添加、JSON 导入导出。
- 变更前自动备份，最多保留 20 次，可撤销最近修改；删除条目不会删除下载文件。
- 平台、架构和绿色版/安装版偏好会在成功添加后记住，可修改或清除。

个人条目、偏好和历史保存在 `apps-custom/`，发布包只附空模板。分享前请使用导出功能。

```bat
lookup_app.bat --custom-add https://github.com/shellsec/bolemusic
lookup_app.bat --custom-add https://example.org/app.exe --dry-run
```

## 更新列表与批量下载

搜索后按回车或选择操作 2，会按平台保存 `saved_apps_<平台>.json` 并下载。只想先加入，选 3。

在搜索主菜单进入「个人更新清单」，输入序号查看和移除条目，按 `a` 下载当前清单或所有清单。也可以运行 `lookup_app --manage-saved` 或 `run_saved_apps --manage`。按 `i` 可从 `update_log.txt` 导入能匹配到目录的成功下载记录，预览后输入序号或 `a` 全选。

在管理菜单批量下载后，工具会打开一次 `batch_downloads` 下的本次目录，文件按平台存放。安装包需手动运行，便携包需手动解压替换。下载结果和失败原因可查 `update_log.txt`。

`auto_update` 不带应用 ID 时，只处理对应清单中 `enabled: true` 的条目；**明确指定 ID 时不要求启用**。首次使用建议从搜索入口开始。

下载位置由各清单 `root.json` 的 `download_dir` 等设置决定。安装包是否运行取决于条目的 `run_installer`；压缩包不会自动解压。批量处理前先检查所选条目的下载与安装设置。

## 介绍页与游戏频道搜索

`search_soft_pages.bat` 搜索介绍页标题，`search_games.bat` 搜索游戏频道。两者可调用统一的 `GHReleaseFetch.exe` 命令行入口，也可从主菜单选 17 或 18。macOS/Linux 对应入口为 `./search_soft_pages` 和 `./search_games`。

这些是独立的页面索引，结果以打开链接为主，不属于「搜全部清单」的 GitHub 软件条目。索引刷新和监控见 [频道工具说明](tools/soft_page_check/README.md)。

## 常见问题

| 问题 | 处理方式 |
| --- | --- |
| Windows 启动时报 `CATALOGS` 导入错误 | 使用本页最新修复包，覆盖旧 EXE。新版内置模块不会被旁边的旧 `tools/*.py` 覆盖，可保留个人清单和配置。 |
| 只复制一个 EXE 后找不到清单 | 新版使用单 EXE。旧版发布包请完整解压并保留同级数据目录。 |
| 没有更新列表或启用项 | 先运行 `lookup_app` 搜索，选择加入列表或启用，再运行批量入口。 |
| 下载失败、无合适附件 | 查看项目发布页、网络和附件命名规则；部分收录条目仅提供页面入口。 |
| 下载慢或加速入口不可用 | 尝试 GitHub 原始链接；应用下载也会按配置尝试备用来源。 |
| macOS 提示无法验证开发者 | 当前包未签名或公证；确认来源后，按系统安全设置提示处理。 |
| Linux 无法运行 | 确认 CPU 架构和 glibc 环境；此包不适用于 Alpine/musl。 |
| 想查看错误详情 | 在终端运行入口，查看程序目录的 `update_log.txt`；意外启动异常另写 `startup_error.log`，目录不可写时查看控制台输出。 |

清单并不包含所有软件，已收录项目也可能因上游变更失效。可通过自定义清单补充来源，或维护对应条目的匹配规则。

## 从源码运行与打包

源码使用 Python 3.10 或更新版本。发布包用户无需执行以下步骤。

```bash
git clone https://github.com/shellsec/gh-release-fetch.git
cd gh-release-fetch
python -m pip install -r requirements.txt
python lookup_app.py
```

常用命令：

```bash
python lookup_app.py --platform windows --no-prompt drawio
python lookup_app.py --all-catalogs --no-prompt music
python auto_update.py --platform windows drawio
python tools/run_saved_apps.py --help
```

Windows 打包运行 `pack_windows_release.bat`，输出位于 `dist/release/`。详见 [Windows 打包说明](release/windows/PACKAGING.md)。macOS/Linux 当前发布包采用自带 CPython 的便携目录格式，需完整保留运行时目录。

如果要在 Mac 上编译桌面版，使用带 Tk 的 Python 3.10 或更新版本，在仓库根目录运行 `bash tools/build_macos.sh`。构建架构跟随 Python 解释器，产物位于 `dist/macos-arm64/GHReleaseFetch.app` 或 `dist/macos-x86_64/GHReleaseFetch.app`。双击打开时无需另装 Python。设置和下载记录保存在 `~/Library/Application Support/GHReleaseFetch`。此脚本用于本机编译，不包含 Developer ID 签名或 Apple 公证，程序自更新和下载完关机目前是 Windows 功能。

配置字段、镜像回退、下载目录、日志及维护脚本见 [配置与维护参考](docs/reference.zh-CN.md)。桌面全局配置见 [apps/root.json](apps/root.json)，同平台各 JSON 分片的应用 `id` 不可重复。


## 仓库结构

`windows_gui.py` 是桌面入口，`lookup_app.py` 和 `auto_update.py` 提供命令行查询和下载流程。共用模块在 `tools/`，平台清单在 `apps*/`，静态导航网站在 `website/`。测试在 `tests/`，打包脚本和资源分别在 `tools/` 和 `release/windows/`。

在 Windows 上运行 `python windows_gui.py` 可从源码启动桌面版。运行 `powershell -ExecutionPolicy Bypass -File tools/build_exe.ps1` 生成 `dist/exe/GHReleaseFetch.exe`。构建产物、打包依赖和本机日志不纳入源码版本管理。

## 开源许可证

GH Release Fetch 以 [GNU AGPLv3](LICENSE) 发布。MCP 握手提供对应版本源码入口。第三方组件声明见 [NOTICE](NOTICE)。

## 相关项目与支持

[AI 工具导航 aiv123.com](https://aiv123.com/) · [ofox.ai](https://ofox.io/x/aiv123) · [请我喝可乐 / 爱发电](https://ifdian.net/a/shellsec)

可选独立清单：[VibeCodingToolsDown](VibeCodingToolsDown/README.md) · [GiteeExploreHot](GiteeExploreHot/README.md)。它们不属于主菜单「搜全部清单」的默认范围。

## Windows 一键垃圾清理

点击主窗口保存位置栏的「一键垃圾清理」立即在后台执行，无二次确认。再次点击可取消，已删除的文件无法恢复。仅手动执行，不注册计划任务。旧磁盘管理菜单和预览窗口已移除。

- 仅检查已知位置。临时目录顶层的 TMP、TEMP、CACHE 文件及浏览器、缩略图、显卡、编辑器和部分 Qt 缓存通常保留 7 天。INetCache 和 WPS 临时文件保留 14 天，WPS 备份不动。
- pip、npm、NuGet HTTP、Gradle 构建及 Go 缓存保留 30 天，后续构建可能需要重新下载。相关程序运行时跳过对应规则。管理员运行时还检查过期的系统临时文件、90 天前的 Prefetch、CBS 归档和错误报告。更新与传递优化只处理 30 天前的临时文件，不停服务、不主动提权。
- 清理失败任务超过 7 天的合并副本，保留续传分片。清单更新暂存包保留 14 天，旧缓存、转储和轮转下载日志保留 30 天。保留已完成下载、配置、凭据、运行目录及回滚文件。不改休眠、还原点或防护记录。
- 结果显示 C 盘清理前后的净可用空间变化，可能受同期写入影响。分类日志保留 90 天，位于 %LOCALAPPDATA%\GHReleaseFetch\disk_cleanup。不会将逻辑文件大小当作实际释放量。
