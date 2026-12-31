# 更新日志

## 20261231.3 — 目录新增 DSH Go 与 ARTEX 资源

- AI 目录新增 DSH Go：Windows、macOS、Linux 提供页面入口，Android 下载 ARM64 APK，iOS 为未签名 IPA 说明页。
- 安全资源新增 BRTEX、RuoJi6/ARTEX，并更新 BaaRai/ARTEX 简介；三者可在 Windows、macOS、Linux 目录检索。
- 同步远程周榜 Trending 采集与移动端目录审核改动，并补充目录生成脚本和测试。

## 20261231.2 — Windows 模型链接加速转换

- 加速链接转换支持 Hugging Face 公开模型文件的 blob 和 resolve 链接，可在 hf-mirror.com 与官方直连之间切换，支持复制、二维码和加入下载队列。
- 模型主页保留浏览入口，下载仅针对单个文件。带令牌、签名或其他敏感参数的模型链接不转发、不写入转换历史。
- AI → 模型与资源补充按最近更新排序的组织目录和社区搜索入口。社区标签由上传者提供，使用前请核对模型卡、许可及文件校验值。

## 20261231.1 — Windows 新增 CDN 加速线路

- 新增 cdn.gh-proxy.com，支持自动测速选线和手动切换，保留原有线路。
- 链接转换和自定义清单可识别该 CDN 前缀，避免重复加速。

## 20261225.1 — Windows 批量复制项目资料

- 平台目录、我的清单（个人与自定义）、我的关注及热门榜单支持 Ctrl+C 复制仓库 / ID。多选按列表顺序去重，每行一项。
- 右键可复制名称、项目链接和发布页链接。Chrome 扩展优先复制扩展 ID，无仓库的条目使用清单 ID。
- 右键已选项目保留多选，右键其他项目切换到该行。

## 20261221.1 — Windows 一键垃圾清理

- 主窗口新增「一键垃圾清理」，点击立即执行，再次点击取消。移除旧磁盘管理入口，无定时任务。
- 按保留期处理临时文件、浏览器、显卡、开发及应用缓存和下载工具残留。保留已下载文件和可续传分片。
- 记录分类日志、文件数、跳过项、耗时和 C 盘实测净空间变化。无需管理员权限，权限不足时跳过。
- Windows only. Manual, cancellable cleanup with scoped cache rules, download protection and per-run logs.

[上一个含 macOS 和 Linux 安装包的版本](https://github.com/shellsec/gh-release-fetch/releases/tag/20261217.1)

## 20261217.1（2026-12-17）

- 修复 Windows 单文件版长时间运行时，系统临时目录中的 CA 证书被清理后，在线更新清单等 HTTPS 请求失败的问题。
- 将运行文件解压位置移至当前用户的 `%LOCALAPPDATA%\GHReleaseFetch\runtime`，降低证书、内置清单和界面资源被临时文件清理工具误删的风险。保留 HTTPS 证书验证和清单 SHA-256 校验。
- 如果旧版已提示 CA 证书路径无效，请先完全退出并重新打开，再点「检查程序更新」。也可直接下载本页的 Windows 单 EXE，退出旧版后替换。

## 20261215.2（2026-12-15）

- Windows「工具 → 磁盘清理 → 磁盘空间管理」新增安全清理、开发缓存、系统高级筛选，支持推荐选择和取消扫描。
- 一键清理 C 盘仍直接执行，仅处理常规缓存和超过 7 天的 .tmp / .temp 文件，保留任务日志和崩溃转储，不再刷新 DNS。删除前独占打开并复核文件身份，跳过链接、占用、变更文件及 _MEI 目录。
- 支持按磁盘、大小及修改时间分析文件与目录 Top 100，同条件对比上次排行。空间分析只读。
- 新增近 90 天清理回执，分别记录估算、实际删除与各盘可用空间变化，支持复制报告。

## 20261215.1（2026-12-15）

- 修复旧版榜单缓存导致 GitHub Trending 空白的问题，新增手动刷新。各周期独立保留最近一次成功采集的数据。
- GitHub Trending 支持今日、本周、本月，显示总 Star、周期新增、语言和抓取时间。三个周期共用每日更新的榜单文件。
- 支持中文介绍与原文切换。缺少中文摘要时优先显示目录简介，否则保留原文。右键在线翻译会将所选公开简介交给 Google 翻译。
- 增加已收录和已关注标记，右键可打开仓库、复制链接、关注项目。切回目录榜时恢复原平台筛选。

## 20261214.3（2026-12-14）

- 热门榜单内可浏览 GitHub 本周趋势，展示项目介绍、编程语言及本周新增 Star。
- 榜单默认显示最近更新。涨星历史足够时显示本周上升；GitHub 菜单保留官方趋势页入口。

## 20261214.2（2026-12-14）

- 平台目录新增「热门榜单」，支持查看本周上升和最近更新，并复用附件预览、下载与关注入口。
- 榜单独立从远程清单发布，支持 SHA-256 校验、24 小时缓存和刷新失败回退。

## 20261214.1（2026-12-14）

- 「我的关注」支持右键打开 GitHub 仓库和复制仓库链接。
- 新增「全部标为已读」，一次保存所有已查到的最新版本。

## 20261209.1（2026-12-09）

- 「加速链接转换」提供两个独立的二维码按钮。普通 HTTP(S) 链接可直接生成二维码，有转换结果时也可单独生成加速链接二维码。
- 二维码弹窗显示实际编码的地址，支持复制图片和保存 PNG。二维码在本机生成。

## 20261208.3（2026-12-08）

- 个人更新清单、自定义清单新增右键关注项目，跨平台条目按仓库去重。
- 平台目录和我的清单新增复制页面链接、复制 GitHub 仓库地址。目录和关注页的附件预览可复制附件链接。

## 20261208.2（2026-12-08）

- 我的关注新增检查所选、检查全部及可配置检查间隔，定期检查默认关闭。
- 修复窗口较小时下载队列操作按钮显示不完整的问题。
- 平台目录新增游戏资讯网页分类，顶部保留软件资讯搜索，修复 Hybase 标题解码。

## 20261208.1（2026-12-08）

- 新增「我的关注」，支持粘贴仓库地址和从目录、下载历史右键添加。
- 定期检查默认关闭，启用后每 24 小时检查。支持手动检查、未读标记、正式版与预发布筛选、按标签前缀关注。
- 可预览附件并用现有下载队列保存到对应平台目录。

## 20261206.3（2026-12-06）

- 左侧转换历史保存有效 GitHub 链接的原址、结果和线路，支持带参数、片段及直连结果。
- 右侧识别历史保存所有成功解码的内容，包括纯文本、带参数链接和同图多个二维码。
- 两侧各自保存和清空，双击只回填。

## 20261206.2（2026-12-06）

- 二维码识别后提示历史是否保存、跳过或写入失败。已打开的历史窗口实时刷新。

## 20261206.1（2026-12-06）

- 「加速链接转换」页新增独立的转换历史和二维码识别历史，各自支持关闭记录和清空，最多保留 50 条。
- 双击历史记录只回填对应面板。二维码图片和非链接内容不落盘。


## 20261203.1（2026-12-03）

- 下载队列与下载历史支持双击打开实际点击的文件，已完成的 EXE 可直接运行。
- 附件预览支持双击选定附件并加入下载队列。
- 自定义清单支持双击打开条目编辑。

## 20261202.2（2026-12-02）

- 平台目录新增「工具盒」，包含本地视频制作、OPC 从调研到发布、Windows 换机装机三套模板。
- 按步骤选择软件或 Skill，复用下载队列、官方入口和复制安装指令。工具盒读取当前目录，按所选平台匹配条目。
- 本次重新构建 Windows 单 EXE，macOS 和 Linux 安装包继续使用 20261202.1。

## 20261202.1（2026-12-02）

- Windows 顶部菜单在「检查程序更新」左侧新增「推荐收录」，点击打开 GitHub Issue 提交入口。

## 20261127.14（2026-11-27）

- 下载队列右键新增「任务诊断」，显示线路尝试、失败原因、HTTP 响应码、重试等待和复用的分片。支持复制诊断、继续与重试。
- 自动下载会记住同一来源上次成功的线路，优先复用并在失败时继续切线。断点任务仍优先从原线路续传。
- 「工具 → 本地 MCP」新增自检，执行真实握手和清单查询。局域网地址的自检从本机发起。
- 实测 GitHub 直连 21.35 MiB 用时 17.88 秒，SHA-256 一致。受控网络测试确认首次下载后可跳过测速，模拟 HTTP 429 后会切线，分段暂停后只请求剩余字节。

## 20261127.13（2026-11-27）

- Windows 单 EXE 加入本地 MCP，支持本地清单查询、GitHub 搜索、Release 附件预览、加速链接转换和下载队列。可查询进度、速度、线路、保存路径和失败原因。
- 同机 MCP 使用 Windows 本机管道与 stdio。启用局域网后，也可复制当前地址和令牌对应的 Streamable HTTP 安装指令。
- 平台目录操作栏固定显示「复制安装指令」，支持搜索结果和勾选多项。Agent Skills 继续通过在线清单更新。
- 项目许可证统一为 GNU AGPLv3，第三方声明见 NOTICE。

## 20261120.3（2026-11-20）

- 在「预览附件」中双击指定行即可将该附件加入下载队列。Enter 和「加入下载队列」按钮同样可用。

## 20261120.2（2026-11-20）

- Windows 平台目录新增「预览附件」，可查看发布版本、文件名、架构、包类型和大小，手动切换后按所选附件下载。
- 手选附件按原文件名保存。上游提供 SHA-256 时校验摘要。历史里的「批量获取最新版」会重新匹配当前清单。
- 下载规则找不到匹配附件时显示明确提示。已发布的远程清单新增 OpenMTP、FreeFileSync 和 PairDrop。

## 20261119.6（2026-11-19）

- 在「下载历史」旁新增「加速链接转换」页签，支持粘贴 GitHub 链接、自动测速、手动换线、打开和复制。可将原链接或加速链接生成二维码。
- 页签右侧新增「识别二维码」，支持粘贴截图和选择本地图片，全部在本机解码。单个 GitHub 链接自动进入左侧转换，普通链接可复制或打开，多码图片可手动选择结果。

## 20261114.7（2026-11-14）

- 程序自更新在窗口底部显示检查、线路测速、当前下载线路、已下载大小和速度。服务端提供文件大小时会显示百分比。
- 下载完成后显示 SHA-256 校验、等待下载队列空闲及替换重启状态。

## 20261114.5（2026-11-14）

- 程序版本查询遇到网络超时时自动重试一次。
- 自更新优先使用 GitHub Releases 提供的 EXE SHA-256，校验通过后才安排替换和重启。旧发行版仍可使用官方校验文件。

## 20261114.4（2026-11-14）

- 修复在线清单检查在 GitHub 直连超时时提前退出的问题。平台目录和资讯与游戏索引的校验文件均可回退到加速线路。
- 已从直连取得 SHA-256 时，加速下载继续使用该校验值。所有线路失败时继续使用现有清单。

## 20261114.3（2026-11-14）

- 刷新 GitHub 下载线路，保留官方直连和三条已验证镜像，新增 gh.monlor.com、tvv.tw、gh.acmsz.top 和 github.tbap.top。
- 已移除线路的旧配置自动回到测速选线，平台目录下载与链接下载共用候选线路。

## 20261114.2（2026-11-14）

- Windows 桌面版支持检查程序更新。确认后下载并校验新版，等待队列空闲后替换并重启。
- 下载队列支持全部任务成功后关机，可在 60 秒倒计时内取消。

## 20261113-desktop（2026-11-13）

- Windows 单 EXE 内置运行环境、平台清单和网页目录。桌面菜单可切换简体中文和 English，并保存语言偏好。
- 平台目录支持分类、搜索和批量下载。链接加速下载支持 GitHub 发布附件、仓库源码、Git 克隆、直链和 Chrome 原版 CRX。
- 下载队列支持暂停、续传、重试和直接打开已完成的文件。可分别清理下载文件和日志。
- 自定义清单支持从粘贴文本提取来源、预览并去重导入。下载历史可重下原附件或获取最新版。
- 在线清单可独立更新并校验，个人数据存放在 `%LOCALAPPDATA%\GHReleaseFetch`。
- 更新中英文 README，加入主界面截图和 Windows 下载链接。

## 20261113-single-exe（2026-11-13）

- Windows 发行包只包含 `GHReleaseFetch.exe`。原有批处理入口统一调用这一程序。
- 窗口标题显示 `GH Release Fetch - github.com/shellsec/gh-release-fetch`，顶部「GitHub」入口可直接打开项目仓库。

## 20261113-gui-r4（2026-11-13）

- 单 EXE 内置平台目录、网页目录和搜索索引。个人数据保存在 `%LOCALAPPDATA%\GHReleaseFetch`。
- 平台目录、链接下载、我的清单、下载历史共用下载队列，新增资讯和游戏搜索入口。
- 官方清单首次启动后台检查，之后每隔七天检查，也可手动更新。独立目录包支持自适应线路和 SHA-256 校验。

## 20261113-gui-r2（2026-11-13）

- 平台树添加图标，更新图形版 EXE 图标和表格样式。
- 软件右键支持立即下载、打开官网或商店。下载队列右键可打开目录、复制保存路径或查看任务日志。
- 增加明确的批量下载按钮，支持导入旧版个人更新清单。保存位置、队列结果和下载日志可跨重启保留。

## 20261113-gui（2026-11-13）

- 新增 Windows 图形便携版，双击 `GHReleaseFetch.exe` 打开，内置运行环境。
- 平台和分类浏览、关键词搜索、跨平台多选、网页批量下载及官方页面入口可从图形界面使用。
- 下载队列保存任务状态，支持暂停、继续和重试。平台附件、仓库发布包、源码 ZIP 和 Chrome CRX 共用分片下载引擎。
- 仓库入口支持选择发布附件、源码 ZIP、解压、Git 克隆、下载线路和连接数。Chrome 原版 CRX 仍走 Google 官方地址。

## 20261112-platform-catalog（2026-11-12）

- 菜单 1–12 与网页批量下载目录共新增 68 条。Windows、macOS、Linux 各 7 条，Android 9 条，Android TV 与 iOS 各 3 条，Switch 5 条，PS4 11 条，PS5 6 条，Vita 3 条，Xbox 4 条，Linux 掌机 3 条。新增条目按平台与用途浏览，使用官方发布附件或 App Store 页面。
- GitHub 开源 Chrome 扩展列表扩充至 56 款，补充 Consent-O-Matic、SimpleLogin、LeechBlock NG、JSON Formatter、Joplin Web Clipper 等。Bitwarden、Tampermonkey、Dark Reader 等热门条目增加 Chrome 商店 CRX 入口。
- GitHub 开源 Chrome 扩展列表从 19 款扩充到 42 款，新增隐私防护、密码安全、截图录屏、网页测试等用途，并收录 OpenCapture。
- 菜单 1–12 的平台入口可输入 `V` 按分类浏览，支持多选下载或打开官方页面。菜单 15 也使用 `V`，原按键 `l` 仍可用。
- 菜单 15 的「浏览可下载列表」按用途提供 GitHub 开源 Chrome 扩展和 Chrome 商店 CRX 两类入口。普通 GitHub 仓库可直接输入地址。

## 20261112-two-exe-icon（2026-11-12）

- Windows 主程序和下载器换用新的多尺寸图标。

## 20261112-two-exe（2026-11-12）

- Windows 便携包只需 `lookup_app.exe` 和 `auto_update.exe`，无需安装 Python。
- 个人更新清单、软件资讯和游戏页面搜索统一由 `lookup_app.exe` 提供。原有 `run_saved_apps.bat`、`search_soft_pages.bat` 和 `search_games.bat` 保留，主菜单 16、17、18 可直接进入。
- `open_catalog.bat` 继续打开可勾选并批量下载的网页目录，平台附件由 `auto_update.exe` 下载，Chrome CRX 由主程序从 Google 获取。

## 20261112-web-batch（2026-11-12）

Windows 便携包收录 12 个平台的目录。双击 `open_catalog.bat` 后，可在同一网页跨平台勾选条目并直接批量下载。下载调用现有下载器，附件按平台保存到 `catalog_downloads/`，官方页面条目在浏览器打开。

浏览器扩展目录覆盖 23 种用途，Windows 有 83 条，macOS 和 Linux 各有 81 条。菜单 15 支持 Chrome 商店链接或扩展 ID，原版 CRX 可从 Google 下载并续传。下列记录汇总了上一版之后的新增与调整。

- Windows 和 macOS 的游戏分类新增 NX2Apple，分别匹配 Windows x64 构建器和 Apple Silicon 启动器的正式发布附件。
  v1.3.0 的两个 ZIP 均已完整下载，逐文件通过 ZIP 完整性检查，SHA-256 与 GitHub 发布附件记录一致。
- 本地分类目录新增「批量下载」按钮。通过 `open_catalog.bat` 或 `--serve-catalog` 启动后可在网页提交选中项，并查看下载日志和结果。
- 分类展示页支持全部 12 个平台的复选框。菜单 15 可接收跨平台清单，按平台保存附件，Chrome 扩展保存为 CRX，页面条目打开官方入口。
- 浏览器扩展支持多选下载。分类展示页可勾选 Chrome 商店扩展并复制清单，菜单 15 接收多个链接或 ID，搜索结果也可按编号批量下载 CRX。
- 浏览器扩展新增「二维码」用途，收录 ZenQR、QR Lite 和 Offline QR Code Generator。
- 浏览器扩展再新增 32 款，补齐无障碍检查、网页测试、标签管理、协作与反馈、语言学习和辅助阅读等用途。
- 菜单 15 支持 Chrome 商店扩展详情链接和扩展 ID，可打开商店安装或从 Google 下载原版 CRX，支持分段并发和断点续传。
- 浏览器扩展再新增 12 款，包括 Refined GitHub、Tampermonkey、SponsorBlock、KeePassXC-Browser 和 Firefox Multi-Account Containers。
- 浏览器扩展新增 32 款，覆盖开发调试、隐私防护、广告拦截、办公翻译、学习科研、阅读研究、截图录屏、设计与样式、AI 助手、密码安全、笔记剪藏、视频增强、下载与嗅探、效率工具、新标签页和代理与网络。分类展示页支持按用途筛选，新增条目打开官方获取页面。
- Windows、macOS 和 Linux 新增「浏览器扩展」分类。GitHub Accelerator 提供 Chrome／Edge ZIP 和 Firefox XPI 下载入口。FlowPick 和沉浸式翻译的现有扩展条目归入新分类。
- Windows、macOS 和 Linux 的 AI 分类新增 Tokei，用于查看 AI 工具的用量和费用。支持下载 Windows x64 安装包、macOS 通用 DMG 和 Linux amd64 DEB。
- Switch 游戏与串流新增 tico 模拟器前端。当前核查的正式版为 0.8.0，可下载官方 `tico.nro`。
- Switch 配套资料与电脑工具新增 SCCM Switch Toolbox 官方发布页入口，用于在 Windows 上备份、恢复和迁移 Switch SD 卡及 emuMMC。

## 20261109-multiplatform（2026-11-09）

本次补充 12 个平台的 80 条记录。新增项默认关闭批量更新，可在对应平台清单搜索并单独获取。收录范围为 2026-10-09 至 2026-11-09 的正式发布。

| 平台 | 新增 | 分类与项目 |
| --- | ---: | --- |
| Windows | 8 | AI · LokalBot；下载 · Grabline、Firelink；工具 · Kensaku；笔记 · Hubble.md；终端 · psmux；音视频 · MediaMTX；数据库 · based |
| macOS | 8 | AI · LokalBot；下载 · Grabline、Firelink；工具 · Kensaku；效率 · Hop；笔记 · Hubble.md；音视频 · MediaMTX；数据库 · based |
| Linux | 7 | AI · LokalBot；下载 · Grabline、Firelink；工具 · Kensaku；笔记 · Hubble.md；音视频 · MediaMTX；数据库 · based |
| Android | 9 | AI · LokalBot；工具 · Fossify File Manager、Translate You；效率 · Mindwtr、Smartspacer；网络 · Whisper RSS、Feeder；远程与协作 · Side Screen；音视频 · Switch Frame Tap |
| iOS | 7 | 备份 · Proton Drive；安全 · 2FAS Auth；网络与通讯 · NetNewsWire、Ice Cubes、Mlem、Monal；远程与协作 · KDE Connect |
| Android TV | 7 | 桌面与启动器 · Aerial TV、Lounge、RustTV Launcher、Luncher；多媒体 · Wholphin、Vega、Switch Frame Tap |
| Switch | 3 | 日常工具 · SaltyNX；游戏与串流 · Switch Frame Tap；游戏移植 · SwitchWaker |
| PS4 | 5 | 系统与文件 · PS MTP Explorer、Apollo Save Tool；开发与教育 · Scratch Everywhere；多媒体 · JTPlay、TVHP |
| PS5 | 6 | 载荷与网络服务 · PS5 Exporter、PS5 Tailscale；文件与存档 · PS5Save；工具与个性化 · PrefBar、PS5 TabShifter、PoorDS4 |
| Vita | 5 | 应用管理 · PSVitaAlive、VitaForge；实用工具 · VitaFlightRadar；开发与教育 · Scratch Everywhere；游戏移植 · VectorVita |
| Xbox | 3 | 系统工具 · X-Files UWP、Game Vault；开发与教育 · Scratch Everywhere |
| Linux 掌机 | 12 | 系统与插件 · Loadout、PowerDeck、XR Gaming、Achievement Customizer、EGPU Buddy、FSR4Injector；兼容层 · GE-Proton；串流 · chiaki-ng；游戏库与启动器 · Heronite、Heroic Games Launcher、Steam ROM Manager、NonSteamLaunchers |
| **合计** | **80** | **71 条直接下载，9 条官方页面入口** |

同一平台按项目 ID 和仓库去重。跨平台构建保留在各自入口，例如 Switch Frame Tap 的主机端与接收端。iOS 使用 App Store，Monal 指向美国区。初代 Xbox 的 Scratch Everywhere 为 ISO/XBE 包，X-Files UWP 和 Game Vault 面向 Dev Mode。掌机的架构、配套插件和硬件要求见条目说明。

### 下载与操作

- 主菜单 **15 仓库下载**接受 `owner/repo` 和 GitHub 地址，可以获取 Release 附件、源码 ZIP 或 Git 克隆。个人更新清单顺延到 **16**。
- 仓库附件和源码 ZIP 可在 8 条候选线路中测速选线。服务器支持分段时最多使用 8 个连接，资源校验匹配时可续传。切换线路时从头下载以避免混用分片。
- 源码 ZIP 下载后自动保留，回车打开下载目录，也可解压到同名目录并打开。仓库入口输入 `h` 可查看记录、恢复可续传任务或更新已克隆仓库。
- GitHub API 限流时，可从官方发布页的附件列表解析下载链接。

### 便携包

Windows x64 用户可完整解压 ZIP 后运行 `lookup_app.bat`。新增平台条目依赖同包内的 JSON 清单，升级时请保留个人清单和下载记录，并使用新包的程序与清单。
