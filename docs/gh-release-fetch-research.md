# GH Release Fetch 改进调研

## P0 · 统一 Release 元数据与重试策略

将最新版本、指定标签和资产列表的解析集中到同一请求层，供批量更新与仓库下载复用。按请求端点和身份范围缓存元数据，带 `If-None-Match` 复查，收到 `304` 时读取缓存。遇到限流，优先按 `Retry-After` 等待，额度用尽时按 `X-RateLimit-Reset` 等待，持续触发二级限流时有限次指数退避。API 元数据请求排队；同时保留文件传输层独立的并发控制。验收时模拟重复刷新和限流，记录 API 请求数、缓存命中率和最终成功率。[GitHub REST API 最佳实践](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api)

## P0 · 下载、重试和修复共用资产校验

元数据可用时传递资产 ID、大小和 `sha256` 摘要，临时文件通过大小和可用摘要检查后再提交。认证下载可使用资产 API 和 `Accept: application/octet-stream`，处理 `200` 和 `302` 两种结果。验证失败时清理对应失效分片并报告原因，同一规则覆盖直连和备用线路。源码归档优先以 commit SHA 标记内容版本，允许上游重新生成压缩包带来的字节变化。[GitHub Release 资产 API](https://docs.github.com/en/rest/releases/assets#get-a-release-asset) · [GitHub 源码归档稳定性](https://docs.github.com/en/repositories/working-with-files/using-files/downloading-source-code-archives#stability-of-source-code-archives)

## P1 · 用完整下载耗时调优分段与线路选择

仓库已有分段、线路探测、强 ETag 续传和单连接回退。优先补测服务器忽略 Range、下载中更换表示、分片超量和连接中断。确认 `206` 的 `Content-Range` 覆盖请求区间且长度一致，强验证器可用于匹配续传和合并分片。按文件大小和网络环境对比 1、2、4、8 连接，记录到可用文件的总耗时、失败率、重传字节和代理探测流量。用结果决定大文件并发阈值与线路缓存时长。[RFC 9110 If-Range](https://www.rfc-editor.org/rfc/rfc9110.html#name-if-range) · [RFC 9110 合并部分响应](https://www.rfc-editor.org/rfc/rfc9110.html#name-combining-parts)

## P1 · Agent Skills 目录支持技能级筛选与预览

在既有用途和流程分类下，为识别到 `SKILL.md` 的仓库生成技能清单，每项展示 `name`、`description`、技能路径和评审所用的提交 SHA。用户点开后再获取说明正文与辅助文件列表。Git Tree 响应标记 `truncated` 时继续遍历对应子树或明确显示结果不全。验收覆盖单技能仓库、多技能合集、无有效 frontmatter 和截断响应。[Agent Skills 格式规范](https://agentskills.io/specification) · [Agent Skills 渐进披露指南](https://agentskills.io/client-implementation/adding-skills-support) · [GitHub Git Trees API](https://docs.github.com/en/rest/git/trees#get-a-tree)

## P2 · 在下载前说明技能兼容性与来源

详情页显示来源仓库、技能目录、提交、声明的许可证与 `compatibility`，并列出相对路径下的辅助资源和脚本。下载技能时按完整技能目录打包，保留正文内的相对路径。把目标宿主和安装位置放到独立的安装操作中，由用户确认后写入。[Agent Skills 格式规范](https://agentskills.io/specification) · [Agent Skills 客户端集成指南](https://agentskills.io/client-implementation/adding-skills-support)

## 当前实现与建议顺序

本次以 Windows 桌面端和在线目录为范围，阅读现有实现与上游规范，未采集实际速度数据。20261127.13 已验收同机 Codex 清单查询，跨电脑 HTTP 连接仍需实测。

| 优先级 | 建议 | 现状与可验收结果 |
| --- | --- | --- |
| P0 | 下载与更新诊断 | 下载、清单刷新和 MCP 已有各自状态。补一个任务详情和可复制诊断，区分 DNS、TLS、超时、限流、内容校验和保存失败，显示各次尝试线路和可重试时间。导出时移除令牌、URL 查询参数和本机用户路径。 |
| P0 | 清单通过加速线路时独立验签 | 当前先读官方 SHA-256，官方不可达时允许同一加速线路提供 ZIP 和校验文件。增加内置公钥的一份签名清单，包含版本、哈希和过期时间。替换前验签并拒绝旧修订号，旧缓存继续可用。灰度阶段先确认现有客户端与 Pages 的兼容。[TUF 安全模型](https://theupdateframework.github.io/docs/security/) |
| P1 | 更快开始下载 | 路线测速有五分钟进程内缓存，冷启动会等候全部探测结果。按网络及下载来源保存最近成功线路，优先直接试用，慢或失败再切线，空闲时补测。保留强 ETag 与范围校验，同一文件的分片继续绑定原下载线路，除非能验证内容一致。[aria2 线路反馈与性能记录](https://aria2.github.io/manual/en/html/aria2c.html#cmdoption-uri-selector) |
| P1 | 批量任务的并发预算 | 当前桌面队列同一时刻仅执行一个下载。可加“最多同时下载 2 个任务”的可调选项，小附件每个用少量连接，大文件优先分段，并限制每主机总连接数。验证暂停、继续、同名保存和自动关机。 |
| P1 | MCP 连接自检 | 本机 stdio 与局域网 HTTP 分开判定。用真实握手、鉴权及 `catalog_search` 结果显示状态。局域网需要第二台电脑覆盖允许、拒绝、令牌轮换和网络切换，状态栏监听地址仅用于显示配置。 |
| P2 | Skill 预览与安装清单 | 在现有「复制安装指令」前按需预览仓库内的 `SKILL.md`、子技能、来源版本和上游写明的依赖。支持按子技能勾选、按单次目标复制，批量只输出选中的 Skill。默认建议明确版本，方便复现和回滚。 |
| P2 | 可分享下载任务单 | 将多选中的项目、平台、架构、已选附件版本和 SHA-256 导出为可导入的任务单。导入时预览并去重，可从同一批任务复现下载。排除令牌、签名链接、本地路径与历史。 |

优先记录冷启动点击到首字节、端到端下载耗时、续传命中率、不同线路成功率、MCP 握手耗时和目录缓存命中率。同一组直连慢、限流、断网重连、镜像返回 HTML、旧清单、磁盘空间不足场景可用于回归。路线和并发调整的采用条件是首字节和总耗时改善，同时续传完整性与失败率保持稳定。

实现位置：[下载引擎](../tools/download_engine.py)、[在线目录更新](../tools/catalog_update.py)、[程序更新](../tools/program_update.py)、[桌面队列](../windows_gui.py)、[MCP 桌面入口](../tools/gui_mcp.py)、[本机管道](../tools/mcp_pipe.py)。

