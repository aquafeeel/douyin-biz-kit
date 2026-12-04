# 抖音电商运营与私域变现助手 · douyin-biz-kit

基于抖音开放平台官方命令行工具（`douyin-open-cli v1.0.6+`）打造的**纯商业化 Agent Skill**。专为电商老板、带货博主与抖音运营团队设计，零重依赖（仅需 Python 3.10+ 标准库），内置**自动体检与实战自进化机制（双轮 RSI）**。

装进豆包桌面端、Claude Code、Codex 等 AI 助手之后，不用记任何英文命令、不用懂代码，直接用平时说话的大白话就能让它帮你干这 **7 件实在事**：

| 玩法 | 你这样说 | 它做什么 |
| --- | --- | --- |
| **1. 拆爆款、挖买家痛点** | 「帮我拆一下这条抖音，看看评论区买家都在问啥、吐槽啥」+ 链接或口令 | 拉回完整口播文稿、收藏/转发比例、热评和楼中楼；**连挂车带货视频也能扒评论区**，一眼揪出刷单水军、买家真实顾虑并给出截流选题 |
| **2. 选品看赛道、定视频时长** | 「帮我看看最近 7 天抖音上【跨境电商】好不好做，图文和视频谁更强？」 | 同时扫普通视频和图文（自动补齐图文点赞收藏），按「1 分钟内 / 1–5 分钟 / 5 分钟以上」本地精准分桶，算清各档中位点赞、收藏率与**破千爆款率** |
| **3. 扒同行对标账号** | 「帮我扒一下同行账号【某同行昵称】，看看他靠什么起量的」 | 自动剔除同名假号，拉回高赞代表作样本，拆出主力起量系列、标题句式与转化钩子 |
| **4. 追真实涨粉、做账号复盘** | 「看看我今天涨粉没，帮我复盘一下我的抖音号」 | 拉取**真实公开粉丝数**与作品互动存入每日快照，导出可直接用 Excel 打开的表格；连续跑两天即可算出每日净涨粉、哪条视频真带粉、哪些 30 天老视频还在长尾吸粉 |
| **5. 盯评论区客户、防差评翻车** | 「帮我查查评论区有没有漏回的客户提问或差评，按紧急程度排给我」 | 自动跳过零评论作品，并真实核验楼中楼跳过你回过的评论；按「🚨 紧急公关风险 / ⚠️ 信任与 AI 质疑 / 💰 准客户询价 / 🤝 商务合作」分级排序 |
| **6. 商业视频/图文备发** | 「帮我把这个视频/图片准备好发抖音，挂上小程序或门店，禁止下载」 | 支持普通视频与多图图文（Slides），原生支持**小程序推广挂载、本地生活门店 POI 推广、防搬运禁下载**；视频太大自动用 `ffmpeg` 压制防 120 秒上传超时，**默认停在发布前等你点头** |
| **7. 造 24 小时卖货 AI 分身 + 克隆声音** | 「帮我做一个自动回私信、发橱窗商品卡和服务卡的抖音分身」 | 一键拉取官方模板生成零成本规则分身，直接往聊天里甩**橱窗商品卡、服务卡、小程序卡、爆款视频卡**；内置口语差评强风控拦截（遇骂人投诉自动闭嘴）、自动拦截占位符死链并本地验收打包；另支持从口播视频提取人声克隆老板音色 |
| **附：工具箱自动体检升级** | 「帮我体检一下抖音工具箱，看看有没有新版本」 | 自动探测抖音 CLI 官方新版、扫描命令树与官方文档差异、跑 10 个核心商业接口全只读体检；干活遇到新坑还会主动提议把修复写回工具箱，越用越稳 |

---

## 它能不能……

全部基于 **CLI 1.0.6 + 真实抖音账号** 逐项实测过的结论（接口真实细节与踩坑记录持续沉淀在 [experience/经验.md](experience/经验.md)）：

- **能不能拿到真实涨粉数？** 能！CLI 1.0.6 已开放公开粉丝数接口，配合每日快照就能算每天净涨粉/掉粉与爆款涨粉归因。但播放量和完播率接口依然没有。
- **能不能拆挂车带货视频？** 能拆评论区！挂车类商业视频在作品详情接口里常不可见，但本工具会自动优雅降级，把一级评论和楼中楼完整拉下来，专门挖水军、买家顾虑和截流选题。
- **能不能帮我自动回私信、发商品卡卖货？** 能。通过抖音官方「自建代码分身」能力，可以生成自己的分身代码包托管到抖音云，在私聊和 AI 聊天窗里按关键词自动弹出橱窗商品卡、服务卡、小程序卡或代表作视频卡（不接大模型也能零成本跑；遇到骂人/投诉/维权自动跳过绝不帮倒忙）。
- **能不能替我批量去别人视频底下发广告评论？** 不做。平台明确禁止批量营销与骚扰刷评，本工具死守红线不做批量自动评论；自家评论区回复也必须逐条经你确认后再发。
- **能不能替我直接发抖音？** 能，但**默认永远停在发布前一步**。先把完整标题、话题、封面、可见范围、挂载的小程序/门店摊开给你看，你明确说“发”才执行正式投稿。
- **能不能跳过豆包自带浏览器、强制走高精度 CLI？** 可以。在豆包桌面端等自带浏览器的宿主里，如果它偶尔想开网页爬，直接加一句「只用抖音 CLI」即可。

---

## 安装

1. 先按抖音官方指南安装 `douyin-open-cli` 并扫码登录一次：
   [抖音开放 CLI 安装指南](https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md)
2. 下载本仓库（或 Releases 中的 `douyin-biz-kit-*.zip`），把 `douyin-biz-kit/` 文件夹放进你的 AI 助手 Skill 目录（例如 `~/.agents/skills/douyin-biz-kit/` 或 `~/.claude/skills/douyin-biz-kit/`），**新开一个对话**即可直接用中文大白话使用。
3. **零重依赖**：核心功能只用 Python 3.10+ 标准库；仅在需要压制大视频/提取人声时按需调用本机 `ffmpeg`，在本地验收自建分身代码包时按需调用 Node.js 18+。

不会装？直接把这个仓库地址发给你的 AI 助手，说一句：**「帮我安装抖音开放 CLI 并全局安装这个仓库里的 Skill」**，让它自己装。

---

## 你需要知道的

- **权限与撤销**：抖音 CLI 扫一次码会一次性授予默认权限；不想用了随时可以在抖音 App「设置 — 授权管理」里一键撤销。
- **数据与安全闸**：所有拉下来的本地快照、CSV 表格都只存在你自己的电脑上。**所有写操作（上传素材、正式发布、发评/回评、建分身、改人设、开关场景、升级工具箱）一律先给你看具体方案，等你明确确认才执行**；任何写操作超时绝不自动重试，防止重复发视频或重复回评。
- **关于接口口径的实话**：
  - 抖音 `video list` 接口返回的作品数可能少于主页公开总数（受限于图文、私密或接口过滤），本工具会同时列出两个数字并写清口径；
  - 服务端按时长筛选（`search all --duration`）实测存在假过滤和报错，本工具已全部改为拉取多页真实数据后在**本地精确分桶**；
  - 商业挂车视频、分身协议条款、120 秒上传超时等一线实测坑均已记录在 [experience/经验.md](experience/经验.md) 并在脚本里做了兜底。
- **合规声明**：请遵守《抖音 CLI 开放接口使用说明》与平台规范，不刷量刷评、不批量骚扰、AI 生成内容按平台要求如实标识。本项目为开源社区工具，与抖音官方无隶属或合作关系。

---

## 致谢

本项目在构思与部分工程规范上受到 [alchaincyf/huashu-douyin-kit](https://github.com/alchaincyf/huashu-douyin-kit) 的启发，在此基础上彻底剥离 C 端娱乐玩法与重依赖，面向电商与商业增长场景围绕 `douyin-open-cli v1.0.6+` 进行了全面重构与自进化体系扩展。

---

## English

**douyin-biz-kit** is a commercial-focused Agent Skill built on Douyin's official `douyin-open-cli` (v1.0.6+), designed for e-commerce operators, creators, and growth teams. Zero heavy dependencies (Python 3.10+ stdlib only) with built-in **dual-loop RSI (Recursive Self-Improvement)** for CLI version tracking, schema drift probing, and field-tested self-healing.

- **Competitor & Viral Breakdown**: Full transcript + engagement ratios + top comments & nested replies, with graceful fallback for commercial cart-linked videos.
- **Cross-Format Niche Radar**: Combines video and image-text search (auto-enriched via batch `video get`) with local duration bucketing (`<1m` / `1–5m` / `5m+`), median/mean likes, collect rate, and 1k+ viral rate.
- **Competitor Account Profiling**: Pure-CLI high-engagement sampling with `OpenUserId` majority-vote deduplication.
- **Follower Attribution & Account Audit**: Daily snapshots combining real `follower-count` and per-work deltas, evergreen 30d+ video detection, and Excel-ready UTF-8 BOM CSV export.
- **Comment Triage Sentinel**: Auto-skips zero-comment works and author-replied threads (verified via `reply-list` + `open_id`), prioritizing PR risks, AI/trust doubts, pricing inquiries, and business leads.
- **Commercial Multi-Format Publishing**: Video & Slides (`publish_way=1`) with mini-app, POI commerce, anti-download controls, optional `ffmpeg` auto-compression to beat the 120s upload timeout, always stopping before publish for explicit confirmation.
- **Private-Traffic AI Avatar Studio & Voice Cloning**: Pulls the official Node.js 18 high-code avatar template, generates rule-routed `agent.js` with showcase product / service / mini-app / video cards, built-in negative-comment risk guard, placeholder validation, `/healthz`-polled local runtime verification, and compliant ZIP packaging.

MIT licensed. Not affiliated with Douyin.
