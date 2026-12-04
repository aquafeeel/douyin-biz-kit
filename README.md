# 大师兄 · 抖音商业增长工具箱

> **AI邪修实验室出品** ｜ 作者：大师兄 ｜ 公众号：大师兄 Omni-AI ｜ 视频号：AI邪修实验室

### 3 秒看懂它能为你带来什么

- **纯中文大白话操作**：不记英文命令、不写代码，在**小豆（豆包旗下手机端 Personal Agent）、豆包工作桌面端、谷歌 Antigravity、WorkBuddy、Claude Code、Codex** 里直接说话就能干活。
- **手机端随时随地指挥**：装进字节全新 Personal Agent **「小豆」** 后，出门在外掏出手机发条语音，就能拆爆款、查涨粉、盯评论区客户与差评。
- **直击电商增长与变现**：**挂车带货视频照样扒评论区痛点**、**每日真实涨粉归因与 Excel 复盘**、**评论区准客户与差评哨兵**、**24 小时自动发橱窗商品卡的 AI 分身**、**一键同步飞书多维表格作战室**。
- **商业级防翻车护栏**：内置**口语差评强风控**（遇骂人投诉自动闭嘴）、**占位符死链拦截**、**全部写操作二次确认**，绝不擅自发视频或乱回评论。
- **双轮 RSI 自进化体系**：**24 小时无感自动探测 + GitHub 云端哨兵全天候盯梢**，抖音官方一改版第一时间感知适配，越用越稳。

---

## 使用前提：需配套抖音开放 CLI

本工具箱基于抖音官方推出的命令行工具 **`douyin-open-cli`（抖音开放 CLI）** 构建，**不能单独使用**，必须先在本地安装并扫码登录抖音开放 CLI。

两者关系很简单：**抖音开放 CLI** 是抖音官方提供的合法数据通道与执行底座，**本 Skill** 是装在上面的商业运营工作流。你无需自己操作终端，按下方安装方式直接复制一段话发给 AI 助手，它会自动完成抖音开放 CLI 的安装、出码登录与本 Skill 的全局配置。

---

## 安装方式

### 方式一：通过仓库链接自动安装（推荐）

打开**小豆（手机端 Personal Agent）、豆包工作桌面端、谷歌 Antigravity、WorkBuddy、Claude Code、Codex** 等支持 Skill 的 AI 助手，将下方指令直接复制发送：

```text
先帮我安装抖音开放CLI，按这份安装指南装：https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md ，装好后帮我登录，把二维码给我扫。
安装完CLI后再帮我把 https://github.com/aquafeeel/douyin-biz-kit 这个仓库里的 Skill 全局安装好。
```

使用抖音扫描弹出的二维码并确认授权，安装完成后**新开一个对话**即可开始使用。

### 方式二：上传 ZIP 压缩包安装

若当前网络环境不便由 AI 直接拉取 GitHub，可手动下载压缩包上传：

1. 点击本页右侧 **Releases**，下载最新的 `douyin-biz-kit-1.5.0.zip`；
2. 将压缩包上传至豆包工作桌面端或任意支持 Skill 的 AI 助手对话框，并发送以下指令：

```text
先帮我安装抖音开放CLI，按这份安装指南装：https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md ，装好后帮我登录，把二维码给我扫。
安装完CLI后再帮我全局安装我上传的这个SKILL
```

3. 扫码确认授权，安装完成后**新开一个对话**即可使用。

### 运行环境

- 核心功能仅依赖 **Python 3.10+** 标准库，无需安装浏览器爬虫等重型组件；
- 使用大视频压缩或人声提取功能时，按需调用本机 `ffmpeg`；
- 本地验收并打包自建 AI 分身代码包时，按需调用 **Node.js 18+**；
- 如需将抓取的数据统一沉淀到**飞书多维表格**进行团队协作，按需安装飞书官方 [`lark-cli`](https://open.feishu.cn/document/no_class/mcp-archive/feishu-cli-installation-guide.md)。

---

## 进阶可选：接入飞书多维表格统一作战室

平时用本地表格容易文件散落一地、回头找不到，也难跟团队协作。本工具箱内置了**飞书多维表格协同模块**（完全可选，不用飞书的用户照常导出本地 Excel）：

- **一张表管全盘抖音资产**：自动在**你自己的飞书云空间**里创建专属的《大师兄·抖音商业增长作战室》，内置 **《爆款拆解与痛点库》《每日涨粉与作品台账》《评论区客户与舆情工单》** 三张标准表；
- **严格去重、不覆盖人工进度**：按作品 ID、日期、评论 ID 自动去重更新，已有工单绝不覆盖运营人员改过的「处理状态」；
- **数据完全隔离安全**：每位用户都在自己的飞书账号下建自己的表，数据 100% 归个人所有，互不干扰。

### 无脑一键开启（复制粘贴发给 AI 助手即可）

装完上面的抖音工具箱后，直接复制下面这段话发给你的 AI 助手（豆包工作桌面端、小豆、Antigravity、WorkBuddy 等均可）：

```text
帮我安装飞书 CLI：https://open.feishu.cn/document/no_class/mcp-archive/feishu-cli-installation-guide.md ，装好并引导我完成飞书用户授权，然后帮我初始化我的抖音飞书多维表格作战室。
```

完成一次飞书扫码授权后，以后每次拆完爆款、跑完涨粉复盘或扫完评论区客户，顺口加一句**「把结果同步到我的飞书多维表格」**即可全部自动入库。

---

## 手机端实战演示：接入字节「小豆」随时随地指挥

将抖音开放 CLI 与本工具箱安装到字节豆包旗下全新 Personal Agent **「小豆」** 后，**不再受限于电脑前**——出门在外掏出手机打字或按住说话，即可随时驱动整套抖音运营工具箱：

<table>
  <tr>
    <td align="center" width="24%">
      <img src="assets/xiaodou-icon.jpg" width="120" alt="字节小豆 Personal Agent" /><br /><br />
      <b>字节「小豆」</b><br />
      豆包旗下手机端 Personal Agent，装好一次即可全天候随身调用
    </td>
    <td align="center" width="38%">
      <img src="assets/xiaodou-install.jpg" width="260" alt="小豆手机端一键安装实测" /><br />
      <b>手机端一句指令自动安装</b><br />
      直接复制仓库链接发送，自动核验 CLI 并完成全局安装
    </td>
    <td align="center" width="38%">
      <img src="assets/xiaodou-run.jpg" width="260" alt="小豆手机端大白话实战实测" /><br />
      <b>手机端大白话实战执行</b><br />
      直接说话下指令，严守真实口径、自动补全互动并直出结论
    </td>
  </tr>
</table>

---

## 核心商业功能

安装完成后，直接用日常中文对话即可触发对应能力：

| 功能 | 对话示例 | 核心能力 |
| --- | --- | --- |
| **1. 拆爆款、挖买家痛点** | 「帮我拆一下这条抖音，看看评论区买家都在问啥、吐槽啥」+ 链接或口令 | 提取完整口播文稿、收藏/转发/评论三比值、热评与楼中楼；**就算对方是挂车带货视频也能自动降级扒全评论区**，**一眼揪出刷单水军、买家真实顾虑并出 3 个截流选题** |
| **2. 选品看赛道、定视频时长** | 「帮我看看最近 7 天抖音上【跨境电商】好不好做」 | 抖音官方服务端与 CLI 1.0.10 已同步下线搜索接口，当前暂不可用；请直接丢同行视频链接走功能 1 深拆，**待官方重开后由 RSI 哨兵自动感知恢复** |
| **3. 扒同行对标账号** | 「帮我扒一下同行账号【某同行昵称】」 | 依赖搜索接口，随官方服务端同步下线暂不可用；建议直接收集同行代表作链接逐条深拆 |
| **4. 追真实涨粉、做账号复盘** | 「看看我今天涨粉没，帮我复盘一下我的抖音号」 | 采集**真实公开粉丝数**与作品互动存入每日快照，**一键导出 Excel 表格**；持续追踪可算清**每日净涨粉、单条视频涨粉归因与 30 天以上长尾吸粉老视频** |
| **5. 盯评论区客户、防差评翻车** | 「帮我查查评论区有没有漏回的客户提问或差评，按紧急程度排给我」 | **自动跳过零评论作品，真实核验楼中楼跳过已回评论**；按**紧急公关风险、信任与 AI 质疑、准客户询价、商务合作**分级排队，审核后可经 AI 分身精准补回 |
| **6. 商业视频压制与投稿备发** | 「帮我把这个大视频压小防超时」 | **`ffmpeg` 智能压制大视频**全版本可用；抖音官方已在 CLI 1.0.10 同步下线命令行投稿接口，压制后请前往抖音创作者中心网页发布 |
| **7. 造 24 小时卖货 AI 分身与主动触达** | 「帮我做一个发商品卡的抖音分身，或让分身补回漏回的历史评论、给老客推消息」 | 一键生成零成本规则分身，**私聊与 AI 聊天窗自动弹出橱窗商品卡、服务卡、小程序卡、作品卡**；内置**口语差评强风控自动闭嘴**、**占位符死链拦截**；支持 **CLI 1.0.10 分身精准补回历史评论与主动推送 AI 聊天消息** |
| **8. 克隆老板自己的分身音色** | 「帮我把这段口播视频提取声音，准备克隆我的抖音分身音色」 | 拉取官方录音台词，支持**直接从过往高清口播视频提取清晰人声**并转码控制在 8MB 以内，免去对着麦克风尴尬读稿 |
| **9. 同步飞书多维表格统一作战室** | 「把今天的复盘、拆解和评论待办同步到我的飞书多维表格」 | 可选接入飞书官方 `lark-cli`，**一键建好包含《爆款拆解库》《每日涨粉台账》《评论区客户工单》的统一多维表格**；**按 ID 自动去重更新、绝不覆盖运营已改的处理状态**，告别文件散落难找 |
| **10. 双轮 RSI 自动体检与自进化** | 「帮我体检一下抖音工具箱，看看有没有新版本」 | **24 小时静默探测抖音 CLI 与本仓库新版**、经确认升级、**全量命令树 Diff 与 10 项核心接口只读体检**，实战踩坑持续自修复 |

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

### 我已经装了抖音开放 CLI，为什么还要装这个 Skill？

一句话说透：**裸用官方 CLI 是拿到一箱零件和螺丝刀，装上本 Skill 是直接开上带自动驾驶和防撞系统的整车。** 官方 CLI 解决的是“能不能连上抖音”，本 Skill 解决的是“怎么真正帮电商老板省时间、防翻车、赚到钱”：

| 对比维度 | 裸用抖音开放 CLI | 使用「大师兄 · 抖音商业增长工具箱」 |
| --- | --- | --- |
| **拆挂车带货视频** | 作品详情常报不存在直接卡死，文稿夹杂上万字截图链接 | **自动解析短链并优雅降级**，照样扒全评论区与楼中楼，直出买家痛点与截流选题 |
| **账号涨粉复盘** | 只吐一个孤零零的粉丝数和三层嵌套英文 JSON，算不出增量 | **自动建每日账本快照 + 导出 Excel**，算清每日净涨粉、单作品归因与 30 天长尾吸粉视频 |
| **评论区找客户** | 接口不返回回复数，极易漏客或重复回复，零评论作品还会空跑 | **自动跳过零评论作品并核验楼中楼真排重**，按公关风险 / 询价 / 合作分级，差评绝不乱回 |
| **造卖货 AI 分身** | 只给空 Node.js 模板，需手写代码；无风控时遇骂人会误回好评 | **中文配置一键生成带商品/服务/小程序卡的分身**，内置**口语差评强风控**与死链拦截 |
| **交互与官方改版** | 满屏英文参数与报错码，官方高频发版极易报错失效 | **全程中文大白话汇报**，内置 **24 小时自动探测 + 云端哨兵 + 动态兼容**，稳扛官方更新 |

---

以下结论均基于抖音开放 CLI 1.0.10 与真实账号逐项实测，接口细节持续维护在 [experience/经验.md](experience/经验.md)：

- **为什么 1.0.10 版 CLI 不能关键词搜视频或命令行发视频了？** 抖音官方在 `v1.0.10` 中于客户端与服务端同步下线了 `search` 搜索分组、`video upload/publish` 投稿命令以及普通账号 `comment create/reply`（旧版客户端亦已被服务端拦截），将 CLI 战略重心全面聚焦于**只读作品/评论/粉丝数据分析 + 全套 AI 分身生态**。本工具箱已做运行时动态兼容与清晰降级提示，待官方重新开放相关权限后，云端 RSI 哨兵将第一时间感知并恢复支持。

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
