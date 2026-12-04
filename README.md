# 大师兄 · 抖音商业增长工具箱（douyin-biz-kit）

> **AI邪修实验室出品** ｜ 作者：大师兄（公众号：大师兄 Omni-AI ｜ 视频号：AI邪修实验室）

专为**电商老板、带货博主与抖音运营团队**打造的商业增长 Agent Skill。零重依赖（仅需 Python 3.10+ 标准库），内置行业领先的**双轮 RSI（Recursive Self-Improvement，自动探测与实战自进化体系）**。装进**豆包工作桌面端、谷歌 Antigravity、WorkBuddy、Claude Code、Codex** 等 AI 助手后，不用记任何英文命令、不用懂代码，直接用平时说话的大白话就能干活，而且工具箱会跟着抖音官方更新和你自己的业务实战**越用越聪明、永不过时**。

---

## 开始前必读：它不能单独使用

本工具箱是**基于「抖音开放 CLI（`douyin-open-cli`）」开发的**，不能单独使用，必须先在你的电脑上安装并扫码登录抖音开放 CLI。

打个简单的比方：
- **抖音开放 CLI** 是抖音官方提供的“合法数据通道与操作底座”（相当于发动机）；
- **本 Skill（douyin-biz-kit）** 是装在上面的“电商自动运营驾驶舱”。

没有抖音开放 CLI，本工具箱自己无法连接抖音。不过完全不用担心——**你不需要自己去敲命令行**，按下面「安装方式」里的方法，直接复制一段话发给你的 AI 助手（如豆包工作桌面端、谷歌 Antigravity、WorkBuddy、Claude Code、Codex 等），它会自动帮你把抖音开放 CLI 装好、弹出二维码给你用抖音扫、再把本工具箱一起装妥。

---

## 安装方式（复制粘贴就行，小白零门槛）

### 方式一：直接把仓库链接 + 指令发给 AI 助手自动安装（最推荐，不用下载 ZIP）

不需要手动下载任何压缩包，直接打开**豆包工作桌面端、谷歌 Antigravity、WorkBuddy、Claude Code、Codex** 等任意支持 Skill 的 AI 助手，把下面这段话原封不动复制粘贴发给它即可：

```text
先帮我安装抖音开放CLI，按这份安装指南装：https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md ，装好后帮我登录，把二维码给我扫。
安装完CLI后再帮我把 https://github.com/aquafeeel/douyin-biz-kit 这个仓库里的 Skill 全局安装好。
```

手机打开抖音扫它弹出来的二维码并点确认授权，提示安装完成后**新开一个对话**，就可以直接用大白话吩咐它干活了。

### 方式二：下载 ZIP 压缩包上传给豆包工作桌面端 / AI 助手（备选）

如果你的网络环境不方便让 AI 直接拉取 GitHub，也可以手动下载压缩包上传：

1. 点击本页面右侧的 **Releases**，下载最新的 `douyin-biz-kit-1.2.0.zip` 压缩包；
2. 打开豆包工作桌面端（或其他支持 Skill 的 AI 助手），把下载好的 ZIP 压缩包上传进对话框，然后**直接复制粘贴下面这段话发给它**：

```text
先帮我安装抖音开放CLI，按这份安装指南装：https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md ，装好后帮我登录，把二维码给我扫。
安装完CLI后再帮我全局安装我上传的这个SKILL
```

3. 扫码确认授权，提示安装完成后**新开一个对话**即可使用。

### 运行环境说明

- 核心功能仅依赖 **Python 3.10+** 标准库，不需要安装浏览器爬虫等笨重组件；
- 仅在需要「自动压制大视频防上传超时」或「从视频里提取老板人声克隆音色」时，按需调用本机 `ffmpeg`；
- 仅在需要「本地验收并打包自建卖货 AI 分身」时，按需调用 **Node.js 18+**。

---

## 九大核心商业功能（全中文大白话直接用）

装好并新开对话后，你不需要说任何英文指令，直接按下面表格里的话术吩咐 AI 就行：

| 功能 | 你直接这样跟 AI 说 | 它能帮你干什么 |
| --- | --- | --- |
| **1. 拆爆款、挖买家痛点** | 「帮我拆一下这条抖音，看看评论区买家都在问啥、吐槽啥」+ 链接或口令 | 拉回完整口播文稿、收藏/转发/评论三比值、热评及楼中楼回复；**就算对方是挂车带货视频也能自动降级把评论区扒全**，一眼揪出刷单水军、买家真实顾虑并给出 3 个截流选题 |
| **2. 选品看赛道、定视频时长** | 「帮我看看最近 7 天抖音上【跨境电商】好不好做，图文和视频谁更强，拍几分钟最容易爆？」 | 同时扫普通视频和图文（自动补齐图文缺失的点赞收藏数据）；绕开服务端假过滤坑，按「1 分钟内 / 1–5 分钟 / 5 分钟以上」本地精准分桶，算清各档中位点赞、均值、收藏率与**破千爆款率** |
| **3. 扒同行对标账号** | 「帮我扒一下同行账号【某同行昵称】，看看他靠什么起量的」 | 自动过滤同名假号，拉回高赞代表作样本，拆出对方主力起量系列、标题句式、互动偏好与转化钩子 |
| **4. 追真实涨粉、做账号复盘** | 「看看我今天涨粉没，帮我复盘一下我的抖音号」 | 拉取**真实公开粉丝数**与作品互动存入每日账本，自动导出可直接用 Excel 打开的表格；连续跑两天即可算出每日净涨粉/掉粉、哪条视频真带粉、哪些发了 30 天以上的老视频还在偷偷长尾吸粉 |
| **5. 盯评论区客户、防差评翻车** | 「帮我查查评论区有没有漏回的客户提问或差评，按紧急程度排给我」 | 自动跳过零评论作品，并真实核验楼中楼跳过你已经回过的评论；按「紧急公关风险 / 信任与 AI 质疑 / 准客户询价 / 商务合作」分级排队，高危差评和报价只提醒不乱回 |
| **6. 商业视频与多图图文备发** | 「帮我把这个视频或几张图准备好发抖音，挂上小程序或门店，禁止别人下载」 | 支持普通视频和多图图文（Slides）备发；原生支持**小程序推广挂载、本地生活门店定位推广、BGM 卡点、禁止下载防搬运**；视频太大自动用 `ffmpeg` 压小体积规避 120 秒上传超时，**永远停在发布前一步等你点头才真发** |
| **7. 造 24 小时卖货 AI 分身** | 「帮我做一个自动回私信、发橱窗商品卡和服务卡的抖音分身，先本地测试打包」 | 一键拉取官方模板生成零成本规则分身，私信和 AI 聊天窗按关键词直接甩**橱窗商品卡、服务预约卡、小程序卡、爆款视频卡**；内置口语差评强风控拦截（遇骂人、维权、智商税等自动闭嘴）；打包前自动拦截未替换的占位符死链并完成本地健康检查验收 |
| **8. 克隆老板自己的分身音色** | 「帮我把这段口播视频提取声音，准备克隆我的抖音分身音色」 | 自动拉取官方录音台词，并支持直接从老板过往的高清口播视频里提取清晰人声、转码控制在 8MB 以内，省去对着麦克风尴尬读稿的麻烦 |
| **9. 双轮 RSI 自动体检与自进化** | 「帮我体检一下抖音工具箱，看看有没有新版本」 | 自动探测抖音 CLI 官方新版、经你确认一键升级、扫描全部命令树与官方文档变化、跑 10 项核心接口全只读体检；平时干活踩到新坑还会主动提议把修复写回工具箱本体并复测固化，越用越稳 |

---

## 核心杀手锏：双轮 RSI 自进化体系

抖音开放 CLI 正处于高频迭代期，官方隔三差五就会新增命令、调整字段或改动返回结构。市面上绝大多数写死的 Skill 只要官方一改版就会直接报废，而 **douyin-biz-kit 内置了可落地的双轮 RSI（Recursive Self-Improvement）工程闭环**：

1. **版本级自进化（紧跟抖音官方迭代，永不掉队）**
   - **主动探测**：随时一句「检查有没有新版本」，自动比对本机与抖音官方最新版本；
   - **安全升级**：经你明确确认后按操作系统自动完成 CLI 与官方配套文档同步升级；
   - **全量 Diff**：递归扫描全部命令树、参数标志与官方文档 SHA256 指纹，与历史基线精准比对，一眼揪出官方新开放的商业能力（如新数据字段、新接口）或破坏性改动；
   - **全只读契约探针**：自动跑通 10 个核心商业接口的只读体检，一旦检测到返回包装或字段漂移，直接定位受影响的脚本文件驱动精准热修补。

2. **实战级自进化（干活踩坑即进化，拒绝一次性临时补丁）**
   - 绝大多数 AI 助手在干活遇到工具报错时，只会临时在旁边写个一次性脚本敷衍交差，下次遇到同样问题照样报错；
   - 本 Skill 在核心协议中立下铁规：只要在真实业务中发现接口口径偏差、报错或不得不绕坑，在交完本次业务结果后，必须主动向你提议将通用容错逻辑直接合入工具箱本体脚本、用真实数据复测通过，并将新规律覆盖写入 `experience/经验.md`；
   - **所有代码级修改均保留“你点头才合入”的人工安全阀**，既实现越用越强，又杜绝 AI 无人监管瞎改把工具改瘫。

---

## 常见问题：它到底能不能……

以下结论全部基于 **抖音开放 CLI 1.0.6 + 真实抖音账号** 逐项实测得出（详细接口边界与踩坑记录持续维护在 [experience/经验.md](experience/经验.md)）：

- **能不能拿到真实涨粉数？** 能。CLI 1.0.6 已开放公开粉丝数接口，每天跑一次快照就能算出每天净涨粉/掉粉与单条视频涨粉归因。但播放量和完播率接口目前官方尚未开放。
- **能不能拆挂车带货视频？** 能拆评论区。挂车类商业视频在作品详情接口里常不可见，本工具会自动降级不中断，直接把一级评论和楼中楼全拉下来，专门挖水军、买家真实卡点和截流选题。
- **能不能自动回私信、发商品卡卖货？** 能。通过抖音官方「自建代码分身」托管能力，可在私聊和 AI 聊天窗里按关键词自动弹出橱窗商品卡、服务卡、小程序卡或代表作视频卡；不接大模型也能零成本跑，遇到差评/投诉/维权自动静默跳过。
- **能不能批量去别人视频底下发广告评论？** 不做。平台明确禁止批量营销与骚扰刷评，本工具死守红线不做批量自动评论；自家评论区回复也必须逐条经你确认后再发。
- **会不会背着我乱发视频或乱改分身？** 不会。所有写操作（上传素材、正式投稿、发评/回评、建分身、改人设、开关场景、升级工具箱）都上了双重确认锁，先用大白话把具体方案列给你看，你明确确认才执行；发布默认永远停在投稿前一步。
- **在豆包工作桌面端里偶尔走网页爬而不是走 CLI 怎么办？** 豆包工作桌面端自带浏览器能力，想强制走高精度官方 CLI 时，提问时带一句「只用抖音 CLI」即可。

---

## 你需要知道的

- **授权与撤销**：抖音 CLI 扫一次码会授予默认权限；不想用了随时可以在抖音 App「设置 — 授权管理」里一键撤销。
- **数据安全**：拉取的本地快照、Excel 表格、分身配置均保存在你自己的电脑上；任何写操作遇到超时严禁自动重试，防止重复投稿或重复回评。
- **真实口径说明**：
  - 抖音作品列表接口返回的数量可能少于主页总作品数（受限于图文、私密作品或接口过滤），本工具会同时报出主页总数和接口返回数，不拿假分母忽悠你；
  - 抖音综合搜索的服务端时长筛选实测存在报错和假过滤，本工具已全部改为拉取多页真实数据后在本地按真实秒数精确分桶。
- **合规声明**：请遵守《抖音 CLI 开放接口使用说明》与平台规范，不刷量刷评、不批量骚扰，AI 生成内容按平台要求如实标识。本项目为开源社区工具，与抖音官方无隶属或合作关系。

---

## 关于作者 · 大师兄

本项目由 AI 知识博主与开发者 **大师兄** 开发并持续维护。如果你在使用过程中遇到问题、想要更多 AI 商业实战工具，或想交流抖音增长与 AI 变现玩法，欢迎通过以下方式找到我：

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

**douyin-biz-kit** is a commercial-focused Agent Skill built on top of Douyin's official **`douyin-open-cli` (v1.0.6+)** for e-commerce operators, creators, and growth teams.

**Prerequisite**: This skill cannot run standalone — it requires installing and signing in to Douyin's official `douyin-open-cli` first (installation guide: https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md).

Core capabilities (zero heavy dependencies, Python 3.10+ stdlib only):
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
