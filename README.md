# 大师兄 · 抖音商业增长工具箱

> **AI邪修实验室出品** ｜ 作者：大师兄 ｜ 公众号：大师兄 Omni-AI ｜ 视频号：AI邪修实验室

专为电商老板、带货博主与抖音运营团队打造的商业增长 Agent Skill。仅依赖 Python 3.10+ 标准库，内置双轮 RSI 自动探测与实战自进化体系。接入**豆包工作桌面端、谷歌 Antigravity、WorkBuddy、Claude Code、Codex** 等 AI 助手后，无需记忆英文命令或编写代码，直接用日常中文对话即可驱动执行。

---

## 使用前提：需配套抖音开放 CLI

本工具箱基于抖音官方推出的命令行工具 **`douyin-open-cli`（抖音开放 CLI）** 构建，**不能单独使用**，必须先在本地安装并扫码登录抖音开放 CLI。

两者关系很简单：**抖音开放 CLI** 是抖音官方提供的合法数据通道与执行底座，**本 Skill** 是装在上面的商业运营工作流。你无需自己操作终端，按下方安装方式直接复制一段话发给 AI 助手，它会自动完成抖音开放 CLI 的安装、出码登录与本 Skill 的全局配置。

---

## 安装方式

### 方式一：通过仓库链接自动安装（推荐）

打开**豆包工作桌面端、谷歌 Antigravity、WorkBuddy、Claude Code、Codex** 等支持 Skill 的 AI 助手，将下方指令直接复制发送：

```text
先帮我安装抖音开放CLI，按这份安装指南装：https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md ，装好后帮我登录，把二维码给我扫。
安装完CLI后再帮我把 https://github.com/aquafeeel/douyin-biz-kit 这个仓库里的 Skill 全局安装好。
```

使用抖音扫描弹出的二维码并确认授权，安装完成后**新开一个对话**即可开始使用。

### 方式二：上传 ZIP 压缩包安装

若当前网络环境不便由 AI 直接拉取 GitHub，可手动下载压缩包上传：

1. 点击本页右侧 **Releases**，下载最新的 `douyin-biz-kit-1.4.0.zip`；
2. 将压缩包上传至豆包工作桌面端或任意支持 Skill 的 AI 助手对话框，并发送以下指令：

```text
先帮我安装抖音开放CLI，按这份安装指南装：https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md ，装好后帮我登录，把二维码给我扫。
安装完CLI后再帮我全局安装我上传的这个SKILL
```

3. 扫码确认授权，安装完成后**新开一个对话**即可使用。

### 运行环境

- 核心功能仅依赖 **Python 3.10+** 标准库，无需安装浏览器爬虫等重型组件；
- 使用大视频压缩或人声提取功能时，按需调用本机 `ffmpeg`；
- 本地验收并打包自建 AI 分身代码包时，按需调用 **Node.js 18+**。

---

## 核心商业功能

安装完成后，直接用日常中文对话即可触发对应能力：

| 功能 | 对话示例 | 核心能力 |
| --- | --- | --- |
| **1. 拆爆款、挖买家痛点** | 「帮我拆一下这条抖音，看看评论区买家都在问啥、吐槽啥」+ 链接或口令 | 提取完整口播文稿、收藏/转发/评论三比值、热评与楼中楼；遇到挂车带货视频自动降级抓全评论区，识别水军、提炼买家顾虑并生成 3 个截流选题 |
| **2. 选品看赛道、定视频时长** | 「帮我看看最近 7 天抖音上【跨境电商】好不好做，图文和视频谁更强？」 | 同时扫描视频与图文并本地精确分桶算破千爆款率；注：抖音官方已在 CLI 1.0.10 下线搜索命令，该功能仅在 CLI 1.0.6–1.0.8 可用，1.0.10+ 请直接丢同行链接走功能 1 深拆 |
| **3. 扒同行对标账号** | 「帮我扒一下同行账号【某同行昵称】，看看他靠什么起量的」 | 自动过滤同名干扰账号拆解代表作；注：依赖搜索接口，仅 CLI 1.0.6–1.0.8 可用 |
| **4. 追真实涨粉、做账号复盘** | 「看看我今天涨粉没，帮我复盘一下我的抖音号」 | 采集真实公开粉丝数与作品互动存入每日快照，自动导出 Excel 表格；持续追踪可计算每日净涨粉、单条视频涨粉归因与 30 天以上长尾常青视频 |
| **5. 盯评论区客户、防差评翻车** | 「帮我查查评论区有没有漏回的客户提问或差评，按紧急程度排给我」 | 自动跳过零评论作品，核验楼中楼跳过已回评论；按紧急公关风险、信任与 AI 质疑、准客户询价、商务合作分级排序，审核后可经 AI 分身精准补回 |
| **6. 商业视频压制与投稿备发** | 「帮我把这个大视频压小防超时」 | `ffmpeg` 智能压制全版本可用；注：命令行直接上传投稿仅 CLI 1.0.6–1.0.8 可用，抖音官方已在 CLI 1.0.10 移除投稿命令 |
| **7. 造 24 小时卖货 AI 分身与主动触达** | 「帮我做一个发商品卡的抖音分身，或让分身补回漏回的历史评论、给老客推消息」 | 拉取官方模板生成零成本规则分身，私聊与 AI 聊天窗按关键词弹出橱窗商品卡、服务卡、小程序卡、作品导流卡；内置口语差评强风控正则、占位符死链拦截与本地验收；支持 **CLI 1.0.8+ 分身精准补回历史评论/楼中楼** 与 **分身主动推送 AI 聊天消息** |
| **8. 克隆老板自己的分身音色** | 「帮我把这段口播视频提取声音，准备克隆我的抖音分身音色」 | 拉取官方录音台词，支持直接从过往高清口播视频提取清晰人声并转码控制在 8MB 以内 |
| **9. 双轮 RSI 自动体检与自进化** | 「帮我体检一下抖音工具箱，看看有没有新版本」 | 自动探测抖音 CLI 与本仓库新版、经确认升级、扫描命令树与官方文档差异、执行 10 项核心接口全只读体检，并在实战中持续修复与沉淀 |

---

## 核心优势：双轮 RSI 自进化体系

抖音开放 CLI 正处于高频迭代期，接口结构与能力持续更新。传统静态 Skill 一旦遇到官方改版极易失效，本项目内置了可落地的 **双轮 RSI（Recursive Self-Improvement）工程闭环**：

1. **版本级自进化**
   - **24 小时静默冷却自动探测**：每 24 小时首次使用本工具箱时自动比对抖音官方 CLI 最新版与本仓库最新 Release；冷却期内零延迟跳过，无更新不打扰；
   - **对话提醒、用户拍板升级**：发现新版后只在对话中告知并由你决定是否升级，绝不静默改动本机；确认后按操作系统自动完成升级；
   - **全量能力 Diff**：递归扫描全部命令树、参数标志与官方文档 SHA256 指纹，与基线快照比对，第一时间发现新开放的商业能力或破坏性改动；
   - **全只读契约探针**：自动运行 10 项核心商业接口只读体检，检测到返回包装或字段漂移时精准定位受影响脚本。

2. **实战级自进化**
   - 在真实业务执行中若发现接口口径偏差、报错或需要绕坑，禁止仅用临时脚本敷衍了事；
   - 交付当前业务结果后，AI 会主动提议将通用容错逻辑合入工具箱本体脚本、使用真实数据复测通过，并将新规律覆盖写入 `experience/经验.md`；
   - 所有代码修改均保留用户确认安全阀，确保越用越稳、不被误改。

---

## 常见问题

以下结论均基于抖音开放 CLI 1.0.10 与真实账号逐项实测，接口细节持续维护在 [experience/经验.md](experience/经验.md)：

- **为什么 1.0.10 版 CLI 不能关键词搜视频或命令行发视频了？** 抖音官方在 `v1.0.10` 中移除了 `search` 搜索分组、`video upload/publish` 投稿命令以及普通账号 `comment create/reply`，将 CLI 战略重心全面聚焦于**只读作品/评论/粉丝数据分析 + 全套 AI 分身生态**。本工具箱已做运行时动态兼容：在 `1.0.10+` 上自动平滑提示，在旧版 `1.0.6–1.0.8` 上仍保留完整搜索与投稿支持。

- **能不能拿到真实涨粉数？** 能。CLI 已开放公开粉丝数接口，配合每日快照可计算净涨粉与单作品归因；播放量与完播率目前官方尚未开放。
- **能不能拆挂车带货视频？** 能拆评论区。挂车类商业视频在作品详情接口中常不可见，本工具会自动降级并完整拉取一级评论与楼中楼。
- **能不能让 AI 分身补回历史评论、主动发消息或发商品卡卖货？** 能。基于抖音官方自建代码分身托管与 CLI 1.0.8 新增能力，既可在私聊和 AI 聊天窗按关键词弹出橱窗商品卡、服务卡、小程序卡与作品卡，也支持经确认后以分身身份精准补回历史评论/楼中楼，或向指定用户主动推送 AI 聊天消息。
- **能不能批量去别人视频底下发广告评论？** 不做。平台明确禁止批量营销与刷评骚扰，本工具严守合规底线；自家评论回复也必须逐条确认后发送。
- **会不会擅自发布视频或修改分身？** 不会。所有写操作均设二次确认锁，展示完整方案经你明确同意后才执行，投稿默认停在发布前一步。
- **在豆包工作桌面端里偶尔走网页爬取怎么办？** 提问时附带一句「只用抖音 CLI」，即可强制走官方 CLI 通道。

---

## 注意事项

- **授权与撤销**：扫码授权后可随时在抖音 App「设置 — 授权管理」中撤销。
- **数据与风控**：本地快照、Excel 表格与分身配置均保存在本机；写操作超时严禁自动重试，避免重复投稿或重复回评。
- **数据口径**：作品列表接口返回数可能少于主页总作品数，本工具会同时列出主页总数与接口返回数；服务端时长筛选存在误差，本工具已统一改为本地按真实秒数分桶。
- **合规声明**：请遵守《抖音 CLI 开放接口使用说明》与平台规范，不刷量刷评、不批量骚扰，AI 生成内容按平台要求如实标识。本项目为开源社区工具，与抖音官方无隶属或合作关系。

---

## 关于作者 · 大师兄

本项目由 AI 知识博主与开发者 **大师兄** 原创开发并持续维护。欢迎通过以下渠道交流合作、反馈问题或获取更多 AI 商业实战工具：

<table>
  <tr>
    <td align="center" width="33%">
      <img src="assets/qr-wechat.jpg" width="220" alt="大师兄微信" /><br />
      <b>个人微信：大师兄</b><br />
      交流合作 / 工具反馈 / 进群领资料
    </td>
    <td align="center" width="33%">
      <img src="assets/qr-gongzhonghao.jpg" width="220" alt="大师兄 Omni-AI 公众号" /><br />
      <b>公众号：大师兄 Omni-AI</b><br />
      深度 AI 商业拆解与工具更新通知
    </td>
    <td align="center" width="33%">
      <img src="assets/qr-shipinhao.jpg" width="220" alt="AI邪修实验室 视频号" /><br />
      <b>视频号：AI邪修实验室</b><br />
      实战演示与 AI 邪修搞钱玩法
    </td>
  </tr>
</table>

---

## English

**douyin-biz-kit** is a commercial-focused Agent Skill built on Douyin's official **`douyin-open-cli` (v1.0.10+)** for e-commerce operators, creators, and growth teams.

**Prerequisite**: This skill cannot run standalone — it requires installing and signing in to Douyin's official `douyin-open-cli` first (installation guide: https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md).

Core capabilities (Python 3.10+ stdlib only):
1. Viral & commercial cart-video breakdown (transcripts, engagement ratios, comments & nested replies)
2. Cross-format niche radar (video + auto-enriched image-text + local duration bucketing with 1k+ viral rate)
3. Competitor account analysis (`OpenUserId` majority-vote deduplication)
4. Real follower attribution snapshots & Excel-ready CSV audit
5. Comment triage sentinel (skips zero-comment works & author-replied threads via `reply-list` + `open_id`)
6. Multi-format commercial publishing prep (Video / Slides, mini-app, POI commerce, anti-download, `ffmpeg` compression, confirm-before-publish)
7. Private-traffic AI avatar studio (showcase product, service, mini-app & video cards, built-in negative-comment risk guard, placeholder blocking & `/healthz`-polled verification)
8. Brand voice cloning prep (`ffmpeg` voice extraction & official script fetch)
9. Dual-loop RSI self-check & upgrade probe

MIT licensed. Not affiliated with Douyin.
