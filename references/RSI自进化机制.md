# RSI（自动探测与自进化）运行协议

抖音开放 CLI 正处于高频迭代期，接口包装、参数名、新开放能力可能随时变动。本 Skill 内置 **RSI（Recursive Self-Improvement）工程闭环**，避免每次 CLI 升级后脚本集体翻车或错失新开放的商业能力。

## 四步自进化闭环

```text
① check   ：对比本机版本与官方最新版本（建议每次重要任务前或每 24 小时触发一次）
   ↓ 发现新版，向用户确认后执行
② upgrade ：升级本机 douyin-open-cli 与官方配套 Skill（必须用户确认 --yes）
   ↓
③ snapshot：扫描新版全部命令树 + 官方 Skill 文档 SHA256，与 experience/cli_snapshot.json 做 Diff
   ↓
④ probe   ：跑一轮全只读真实接口契约探针，核对 wrapper_style 与核心字段是否漂移
   ↓
⑤ evolve  ：Agent 按 Diff 精准执行修复或扩展，重跑验证，更新 experience/经验.md 并 --save 新基线
```

## 常用命令

```bash
# 1. 探测是否有新版本
python scripts/rsi_probe.py check

# 2. 用户确认后执行升级（Windows 自动走 install.ps1 -Force；macOS/Linux 走 self update）
python scripts/rsi_probe.py upgrade --yes

# 3. 对比命令树与官方文档变化（先不覆盖基线）
python scripts/rsi_probe.py snapshot

# 4. 跑全只读契约探针，检查现有商业脚本会不会挂
python scripts/rsi_probe.py probe

# 5. 修复/吸收完新能力后，保存新基线
python scripts/rsi_probe.py snapshot --save
```

## Agent 看到 Diff 后的行动准则

1. **发现 `added_commands`（抖音开放了新能力）**：
   - 只读读取 `changed_official_docs` 里对应的官方 Skill 文档，评估是否属于高价值商业能力（例如：私信读写、播放量/完播率、商品橱窗管理、直播带货数据等）。
   - 向用户汇报“新版本开放了 XX 能力”，询问是否立刻将其集成进本 Skill 的对应商业模块。
2. **发现 `removed_commands` / `changed_flags` / `drift_alerts`（破坏性变更）**：
   - 按探针输出的 `affected_scripts` 精准定位受影响脚本与 `scripts/cli_adapter.py`。
   - 修改代码后必须立刻重跑 `python scripts/rsi_probe.py probe` 与受影响模块的单测，确认全绿后再 `snapshot --save`。
   - 将变更事实写入 `experience/经验.md`（覆盖过时条目，不留冲突记录）。
3. **安全红线**：
   - `upgrade` 必须经用户明确同意后才可传 `--yes`。
   - `probe` 严禁包含任何写操作命令（投稿、发评、改分身等）。
