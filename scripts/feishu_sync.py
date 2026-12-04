"""
飞书多维表格协同模块（可选增强插件，依赖官方 lark-cli）。

核心能力：
1. status         : 检查本机 lark-cli 登录态与已绑定的飞书作战室多维表格。
2. init           : 定位或一键创建「大师兄·抖音商业增长作战室」（含 3 张标准数据表），
                    并把 base_token 与 table_id 持久化到本机 experience/feishu_workspace.json（不进 Git）。
3. sync-breakdown : 将 intel_radar.py breakdown 结果按「作品ID」去重写入《爆款拆解与痛点库》。
4. sync-audit     : 将 growth_audit.py snapshot 结果按「日期_作品ID」批量 Upsert 写入《每日涨粉与作品台账》。
5. sync-comments  : 将 growth_audit.py comment-sentinel 结果按「评论ID」去重写入《评论区客户与舆情工单》
                    （已存在工单仅更新点赞数，绝不覆盖运营已修改的「处理状态」）。
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="[%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("feishu_sync")

SKILL_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_FILE = SKILL_ROOT / "experience" / "feishu_workspace.json"
DEFAULT_BASE_NAME = "大师兄·抖音商业增长作战室"
BATCH_LIMIT = 200  # 飞书多维表格单批写入上限

# 三张标准业务表的字段 Schema（遵循 lark-base +field-create 协议）
TABLE_SCHEMAS: dict[str, dict[str, Any]] = {
    "breakdown": {
        "name": "爆款拆解与痛点库",
        "key_field": "作品ID",
        "fields": [
            {"name": "作品ID", "type": "text"},
            {"name": "作品标题", "type": "text"},
            {"name": "作者昵称", "type": "text"},
            {
                "name": "数据状态",
                "type": "select",
                "multiple": False,
                "options": [
                    {"name": "完整数据", "hue": "Green"},
                    {"name": "挂车视频降级（仅评论）", "hue": "Orange"},
                ],
            },
            {"name": "点赞数", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "评论数", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "收藏数", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "转发数", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "收藏率(%)", "type": "number", "style": {"type": "plain", "precision": 2}},
            {"name": "转发率(%)", "type": "number", "style": {"type": "plain", "precision": 2}},
            {"name": "口播文稿摘要", "type": "text"},
            {"name": "头部热评与痛点摘要", "type": "text"},
            {"name": "拆解时间", "type": "datetime"},
        ],
    },
    "growth": {
        "name": "每日涨粉与作品台账",
        "key_field": "记录主键",
        "fields": [
            {"name": "记录主键", "type": "text"},
            {"name": "快照日期", "type": "text"},
            {"name": "账号昵称", "type": "text"},
            {"name": "当日总粉丝数", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "日净涨粉", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "作品ID", "type": "text"},
            {"name": "作品标题", "type": "text"},
            {"name": "点赞数", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "评论数", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "收藏数", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "转发数", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "日增赞", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "日增收藏", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "收藏率(%)", "type": "number", "style": {"type": "plain", "precision": 2}},
            {"name": "转发率(%)", "type": "number", "style": {"type": "plain", "precision": 2}},
        ],
    },
    "comments": {
        "name": "评论区客户与舆情工单",
        "key_field": "评论ID",
        "fields": [
            {"name": "评论ID", "type": "text"},
            {
                "name": "紧急分级",
                "type": "select",
                "multiple": False,
                "options": [
                    {"name": "紧急公关风险", "hue": "Red"},
                    {"name": "信任与AI质疑", "hue": "Orange"},
                    {"name": "准客户询价", "hue": "Yellow"},
                    {"name": "商务合作", "hue": "Purple"},
                    {"name": "普通提问", "hue": "Blue"},
                    {"name": "一般互动", "hue": "Gray"},
                ],
            },
            {
                "name": "处理状态",
                "type": "select",
                "multiple": False,
                "default_value": ["待处理"],
                "options": [
                    {"name": "待处理", "hue": "Orange"},
                    {"name": "已回复", "hue": "Green"},
                    {"name": "已忽略", "hue": "Gray"},
                ],
            },
            {"name": "优先级分值", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "评论正文", "type": "text"},
            {"name": "评论点赞", "type": "number", "style": {"type": "plain", "precision": 0}},
            {"name": "所属作品ID", "type": "text"},
            {"name": "所属作品标题", "type": "text"},
            {"name": "发现时间", "type": "datetime"},
        ],
    },
}

INTENT_TO_CN: dict[str, str] = {
    "severe_risk": "紧急公关风险",
    "trust_or_ai_doubt": "信任与AI质疑",
    "pricing_inquiry": "准客户询价",
    "collab_biz": "商务合作",
    "question": "普通提问",
    "general": "一般互动",
}


class FeishuSyncError(Exception):
    """飞书 CLI 同步异常"""

    def __init__(self, message: str, code: str = "FEISHU_ERROR") -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _resolve_lark_cmd() -> list[str]:
    """跨平台定位 lark-cli 可执行入口（兼容 Windows .cmd/.ps1 与 macOS/Linux）"""
    found = shutil.which("lark-cli")
    if found:
        if found.lower().endswith(".ps1"):
            ps_bin = shutil.which("pwsh") or "powershell.exe"
            return [ps_bin, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", found]
        return [found]

    if platform.system().lower() == "windows":
        for ext in ("lark-cli.cmd", "lark-cli.exe", "lark-cli.ps1"):
            alt = shutil.which(ext)
            if alt:
                if alt.lower().endswith(".ps1"):
                    ps_bin = shutil.which("pwsh") or "powershell.exe"
                    return [ps_bin, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", alt]
                return [alt]

    raise FeishuSyncError(
        message=(
            "本机未检测到飞书 CLI（lark-cli）。如需同步到飞书多维表格，请先对 AI 助手说："
            "「帮我安装飞书 CLI：https://open.feishu.cn/document/no_class/mcp-archive/feishu-cli-installation-guide.md」"
        ),
        code="LARK_CLI_NOT_FOUND",
    )


def _run_lark(
    args: list[str],
    *,
    json_arg_name: str | None = None,
    json_payload: Any = None,
    timeout: int = 60,
) -> dict[str, Any]:
    """
    执行 lark-cli 命令并解析 JSON 输出。
    复杂 JSON 一律写入无 BOM UTF-8 临时文件并通过 @FILE 传入，规避 Windows 引号转义问题。
    """
    base_cmd = _resolve_lark_cmd()
    cmd = [*base_cmd, *args]
    tmp_path: Path | None = None

    try:
        if json_arg_name and json_payload is not None:
            # NOTE: lark-cli 安全白名单允许 CWD 下的相对路径文件，避免自定义 TEMP 目录（如 D:\Temp）被拒
            fd, tmp_name = tempfile.mkstemp(prefix="_lark_sync_", suffix=".json", dir=str(Path.cwd()))
            os.close(fd)
            tmp_path = Path(tmp_name)
            tmp_path.write_text(json.dumps(json_payload, ensure_ascii=False), encoding="utf-8")
            cmd.extend([json_arg_name, f"@./{tmp_path.name}"])

        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        raw_text = proc.stdout.strip() or proc.stderr.strip()
        if not raw_text:
            raise FeishuSyncError(message=f"lark-cli 无输出 (code={proc.returncode})", code="LARK_EMPTY_OUTPUT")

        # 提取最后一个完整 JSON 对象
        parsed: dict[str, Any] | None = None
        try:
            obj = json.loads(raw_text)
            if isinstance(obj, dict):
                parsed = obj
        except json.JSONDecodeError:
            lines = raw_text.splitlines()
            for idx in range(len(lines) - 1, -1, -1):
                if lines[idx].strip().startswith("{"):
                    try:
                        obj = json.loads("\n".join(lines[idx:]))
                        if isinstance(obj, dict):
                            parsed = obj
                            break
                    except json.JSONDecodeError:
                        continue

        if parsed is None:
            raise FeishuSyncError(message=f"lark-cli 返回非 JSON: {raw_text[:300]}", code="LARK_INVALID_JSON")

        if parsed.get("ok") is False:
            err = parsed.get("error") or {}
            msg = err.get("message") if isinstance(err, dict) else str(err)
            raise FeishuSyncError(
                message=f"飞书接口返回错误: {msg or raw_text[:200]}",
                code=str(err.get("code") if isinstance(err, dict) else "LARK_API_ERROR"),
            )
        return parsed
    finally:
        if tmp_path and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _load_workspace() -> dict[str, Any]:
    if not WORKSPACE_FILE.is_file():
        raise FeishuSyncError(
            message="尚未初始化飞书多维表格作战室，请先运行 python scripts/feishu_sync.py init --yes",
            code="WORKSPACE_NOT_INITIALIZED",
        )
    return json.loads(WORKSPACE_FILE.read_text(encoding="utf-8"))


def _save_workspace(data: dict[str, Any]) -> None:
    WORKSPACE_FILE.parent.mkdir(parents=True, exist_ok=True)
    WORKSPACE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _extract_token_and_tables(base_token: str) -> dict[str, str]:
    """列出 Base 内现有数据表，返回 {table_name: table_id}"""
    resp = _run_lark(["base", "+table-list", "--base-token", base_token, "--as", "user"])
    data = resp.get("data") or {}
    tables = data.get("tables") or data.get("items") or []
    mapping: dict[str, str] = {}
    for t in tables:
        if isinstance(t, dict):
            name = str(t.get("name") or "").strip()
            tid = str(t.get("table_id") or t.get("id") or "").strip()
            if name and tid:
                mapping[name] = tid
    return mapping


def cmd_status() -> dict[str, Any]:
    """检查 lark-cli 安装态、用户登录态以及本地绑定的作战室"""
    auth_resp = _run_lark(["auth", "status"])
    user_ident = ((auth_resp.get("identities") or {}).get("user")) or {}
    ws = json.loads(WORKSPACE_FILE.read_text(encoding="utf-8")) if WORKSPACE_FILE.is_file() else None
    return {
        "lark_cli_ready": True,
        "feishu_user_name": user_ident.get("userName"),
        "feishu_user_available": bool(user_ident.get("available")),
        "workspace_configured": ws is not None,
        "workspace": ws,
    }


def cmd_init(base_name: str, confirmed: bool, explicit_base_token: str = "") -> dict[str, Any]:
    """定位或创建「大师兄·抖音商业增长作战室」及其 3 张标准业务表"""
    if not confirmed:
        return {
            "ok": False,
            "requires_confirmation": True,
            "base_name": base_name,
            "tables_to_prepare": [v["name"] for v in TABLE_SCHEMAS.values()],
            "message": "初始化将在你的飞书云空间查找或新建多维表格，请经用户确认后追加 --yes 执行。",
        }

    # 1. 优先使用显式传入的 base_token，其次按标题查找已有同名作战室，避免重复建表
    base_token = explicit_base_token.strip()
    base_url = f"https://my.feishu.cn/base/{base_token}" if base_token else ""
    if not base_token:
        try:
            tr = _run_lark(["base", "+title-resolve", "--title", base_name, "--as", "user"])
            tdata = tr.get("data") or {}
            candidates = tdata.get("items") or tdata.get("candidates") or []
            if isinstance(tdata.get("base_token"), str) and tdata["base_token"]:
                base_token = tdata["base_token"]
                base_url = str(tdata.get("url") or "")
            elif isinstance(candidates, list):
                for c in candidates:
                    if isinstance(c, dict) and str(c.get("title") or c.get("name") or "").strip() == base_name:
                        base_token = str(c.get("base_token") or c.get("token") or "")
                        base_url = str(c.get("url") or "")
                        break
        except FeishuSyncError:
            pass

    created_new_base = False
    if not base_token:
        # 一次性创建 Base + 首表（爆款拆解与痛点库）与全部字段
        first_schema = TABLE_SCHEMAS["breakdown"]
        c_resp = _run_lark(
            [
                "base",
                "+base-create",
                "--name",
                base_name,
                "--table-name",
                first_schema["name"],
                "--as",
                "user",
            ],
            json_arg_name="--fields",
            json_payload=first_schema["fields"],
        )
        cdata = c_resp.get("data") or {}
        base_obj = cdata.get("base") or {}
        base_token = str(cdata.get("base_token") or base_obj.get("base_token") or base_obj.get("token") or "")
        base_url = str(cdata.get("url") or base_obj.get("url") or "")
        if not base_token:
            raise FeishuSyncError(message=f"创建多维表格未返回 base_token: {cdata}", code="BASE_CREATE_NO_TOKEN")
        created_new_base = True

    if not base_url and base_token:
        base_url = f"https://feishu.cn/base/{base_token}"

    # 2. 核对并补齐三张标准业务表
    existing_tables = _extract_token_and_tables(base_token)
    resolved_tables: dict[str, str] = {}

    for key, schema in TABLE_SCHEMAS.items():
        tname = schema["name"]
        if tname in existing_tables:
            resolved_tables[key] = existing_tables[tname]
        else:
            t_resp = _run_lark(
                [
                    "base",
                    "+table-create",
                    "--base-token",
                    base_token,
                    "--name",
                    tname,
                    "--as",
                    "user",
                ],
                json_arg_name="--fields",
                json_payload=schema["fields"],
            )
            tdata = t_resp.get("data") or {}
            tid = str(tdata.get("table_id") or (tdata.get("table") or {}).get("id") or tdata.get("id") or "")
            if not tid:
                # 兜底重查表列表
                existing_tables = _extract_token_and_tables(base_token)
                tid = existing_tables.get(tname, "")
            if not tid:
                raise FeishuSyncError(message=f"创建数据表「{tname}」后未能获取 table_id", code="TABLE_CREATE_FAILED")
            resolved_tables[key] = tid

    ws_data = {
        "base_name": base_name,
        "base_token": base_token,
        "base_url": base_url,
        "tables": resolved_tables,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    _save_workspace(ws_data)

    return {
        "ok": True,
        "created_new_base": created_new_base,
        "workspace": ws_data,
    }


def _fetch_existing_key_map(base_token: str, table_id: str, key_field: str) -> dict[str, str]:
    """读取目标表已有记录的主键映射 {key_value: record_id}，用于去重 Upsert"""
    fd, tmp_name = tempfile.mkstemp(prefix="_lark_rows_", suffix=".ndjson", dir=str(Path.cwd()))
    os.close(fd)
    tmp_ndjson = Path(tmp_name)
    key_map: dict[str, str] = {}

    try:
        offset = 0
        while True:
            # NOTE: lark-cli --output 拒绝覆盖已存在文件，每页请求前先移除占位文件
            tmp_ndjson.unlink(missing_ok=True)
            resp = _run_lark(
                [
                    "base",
                    "+record-list",
                    "--base-token",
                    base_token,
                    "--table-id",
                    table_id,
                    "--field-id",
                    key_field,
                    "--limit",
                    "2000",
                    "--offset",
                    str(offset),
                    "--format",
                    "ndjson",
                    "--output",
                    f"./{tmp_ndjson.name}",
                    "--as",
                    "user",
                ],
                timeout=60,
            )
            if tmp_ndjson.is_file():
                for line in tmp_ndjson.read_text(encoding="utf-8", errors="replace").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    rid = str(row.get("record_id") or "")
                    kval = row.get(key_field)
                    if rid and kval is not None and str(kval).strip():
                        key_map[str(kval).strip()] = rid

            data = resp.get("data") or {}
            has_more = bool(data.get("has_more"))
            count = int(data.get("records_count") or 0)
            if not has_more or count <= 0:
                break
            offset += count
        return key_map
    finally:
        tmp_ndjson.unlink(missing_ok=True)
        manifest_path = tmp_ndjson.with_suffix(".manifest.json")
        manifest_path.unlink(missing_ok=True)


def _upsert_records(
    base_token: str,
    table_id: str,
    key_field: str,
    records: list[dict[str, Any]],
    *,
    update_fields_only: list[str] | None = None,
) -> dict[str, int]:
    """
    串行分批（每批 ≤ 200 条）执行去重 Upsert：
    - 已有主键：执行 +record-batch-update（若指定 update_fields_only 则仅更新白名单字段，保护人工状态列）；
    - 新主键：执行 +record-batch-create。
    """
    existing_map = _fetch_existing_key_map(base_token, table_id, key_field)
    to_create: list[dict[str, Any]] = []
    to_update: dict[str, dict[str, Any]] = {}

    for rec in records:
        kval = str(rec.get(key_field) or "").strip()
        if not kval:
            continue
        if kval in existing_map:
            rid = existing_map[kval]
            if update_fields_only is not None:
                patch = {k: rec[k] for k in update_fields_only if k in rec}
                if patch:
                    to_update[rid] = patch
            else:
                to_update[rid] = rec
        else:
            to_create.append(rec)

    created_count = 0
    for start in range(0, len(to_create), BATCH_LIMIT):
        batch = to_create[start : start + BATCH_LIMIT]
        _run_lark(
            ["base", "+record-batch-create", "--base-token", base_token, "--table-id", table_id, "--as", "user"],
            json_arg_name="--json",
            json_payload={"create_records": batch},
        )
        created_count += len(batch)

    updated_count = 0
    upd_items = list(to_update.items())
    for start in range(0, len(upd_items), BATCH_LIMIT):
        batch_dict = dict(upd_items[start : start + BATCH_LIMIT])
        _run_lark(
            ["base", "+record-batch-update", "--base-token", base_token, "--table-id", table_id, "--as", "user"],
            json_arg_name="--json",
            json_payload={"update_records": batch_dict},
        )
        updated_count += len(batch_dict)

    return {"created": created_count, "updated": updated_count}


def cmd_sync_breakdown(input_json: Path, confirmed: bool) -> dict[str, Any]:
    """同步 intel_radar.py breakdown 输出到《爆款拆解与痛点库》"""
    ws = _load_workspace()
    data = json.loads(input_json.read_text(encoding="utf-8"))
    vid = str(data.get("video_id") or "")
    if not vid:
        raise FeishuSyncError(message="输入 JSON 缺少 video_id 字段", code="INVALID_INPUT")

    if not confirmed:
        return {
            "ok": False,
            "requires_confirmation": True,
            "target_table": TABLE_SCHEMAS["breakdown"]["name"],
            "records_count": 1,
            "video_id": vid,
            "message": "请向用户确认写入目标表与条数后追加 --yes 执行。",
        }

    stats = data.get("stats") or {}
    ratios = data.get("ratios") or {}
    is_degraded = str(data.get("meta_status") or "ok") != "ok"
    top_comments = data.get("top_comments") or []
    comments_summary = "\n".join(
        f"[{c.get('digg', 0)}赞] {str(c.get('text') or '').strip()}" for c in top_comments[:12]
    )

    record = {
        "作品ID": vid,
        "作品标题": str(data.get("title") or ("挂车商业视频（接口隐藏标题）" if is_degraded else "")),
        "作者昵称": str(data.get("author_nickname") or ""),
        "数据状态": ["挂车视频降级（仅评论）" if is_degraded else "完整数据"],
        "点赞数": int(stats.get("digg") or 0),
        "评论数": int(stats.get("comment") or data.get("comments_sampled") or 0),
        "收藏数": int(stats.get("collect") or 0),
        "转发数": int(stats.get("share") or 0),
        "收藏率(%)": float(ratios.get("collect_to_digg_pct") or 0.0),
        "转发率(%)": float(ratios.get("share_to_digg_pct") or 0.0),
        "口播文稿摘要": str(data.get("transcript") or "")[:1800],
        "头部热评与痛点摘要": comments_summary[:1800],
        "拆解时间": int(datetime.now(timezone.utc).timestamp() * 1000),
    }
    res = _upsert_records(ws["base_token"], ws["tables"]["breakdown"], "作品ID", [record])
    return {"ok": True, "base_url": ws["base_url"], "table": TABLE_SCHEMAS["breakdown"]["name"], **res}


def cmd_sync_audit(input_json: Path, confirmed: bool) -> dict[str, Any]:
    """同步 growth_audit.py snapshot 快照 JSON 到《每日涨粉与作品台账》"""
    ws = _load_workspace()
    data = json.loads(input_json.read_text(encoding="utf-8"))

    # 兼容直接传 snapshots/YYYY-MM-DD.json 或传 snapshot 命令 stdout JSON
    if "works" in data and isinstance(data["works"], list):
        snap_date = str(data.get("date") or datetime.now().strftime("%Y-%m-%d"))
        account = data.get("account") or {}
        works = data["works"]
        follower_delta = int(data.get("follower_delta") or 0)
    elif "snapshot_file" in data:
        snap_raw = json.loads(Path(data["snapshot_file"]).read_text(encoding="utf-8"))
        snap_date = str(snap_raw.get("date") or data.get("date") or datetime.now().strftime("%Y-%m-%d"))
        account = snap_raw.get("account") or data.get("account") or {}
        works = snap_raw.get("works") or []
        follower_delta = int(data.get("follower_delta") or 0)
    else:
        raise FeishuSyncError(message="无法识别涨粉快照 JSON 结构", code="INVALID_INPUT")

    if not confirmed:
        return {
            "ok": False,
            "requires_confirmation": True,
            "target_table": TABLE_SCHEMAS["growth"]["name"],
            "records_count": len(works),
            "snapshot_date": snap_date,
            "message": f"即将同步 {snap_date} 的 {len(works)} 条作品台账记录到飞书多维表格，请确认后追加 --yes。",
        }

    records: list[dict[str, Any]] = []
    for w in works:
        vid = str(w.get("item_id") or "")
        if not vid:
            continue
        records.append(
            {
                "记录主键": f"{snap_date}_{vid}",
                "快照日期": snap_date,
                "账号昵称": str(account.get("nickname") or ""),
                "当日总粉丝数": int(account.get("follower_count") or 0),
                "日净涨粉": follower_delta,
                "作品ID": vid,
                "作品标题": str(w.get("title") or "")[:200],
                "点赞数": int(w.get("digg") or 0),
                "评论数": int(w.get("comment") or 0),
                "收藏数": int(w.get("collect") or 0),
                "转发数": int(w.get("share") or 0),
                "日增赞": int(w.get("delta_digg") or 0),
                "日增收藏": int(w.get("delta_collect") or 0),
                "收藏率(%)": float(w.get("collect_pct") or 0.0),
                "转发率(%)": float(w.get("share_pct") or 0.0),
            }
        )

    res = _upsert_records(ws["base_token"], ws["tables"]["growth"], "记录主键", records)
    return {"ok": True, "base_url": ws["base_url"], "table": TABLE_SCHEMAS["growth"]["name"], **res}


def cmd_sync_comments(input_json: Path, confirmed: bool) -> dict[str, Any]:
    """同步 growth_audit.py comment-sentinel 输出到《评论区客户与舆情工单》"""
    ws = _load_workspace()
    data = json.loads(input_json.read_text(encoding="utf-8"))
    todos = data.get("high_priority_todos") or []

    if not confirmed:
        return {
            "ok": False,
            "requires_confirmation": True,
            "target_table": TABLE_SCHEMAS["comments"]["name"],
            "records_count": len(todos),
            "message": f"即将同步 {len(todos)} 条待办评论工单到飞书多维表格（已存在工单不会覆盖处理状态），请确认后追加 --yes。",
        }

    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    records: list[dict[str, Any]] = []
    for item in todos:
        cid = str(item.get("comment_id") or "")
        if not cid:
            continue
        intent_cn = INTENT_TO_CN.get(str(item.get("intent") or "general"), "一般互动")
        records.append(
            {
                "评论ID": cid,
                "紧急分级": [intent_cn],
                "处理状态": ["待处理"],
                "优先级分值": int(item.get("priority_score") or 0),
                "评论正文": str(item.get("text") or "")[:1000],
                "评论点赞": int(item.get("digg") or 0),
                "所属作品ID": str(item.get("video_id") or ""),
                "所属作品标题": str(item.get("video_title") or ""),
                "发现时间": now_ms,
            }
        )

    # 已有工单仅更新点赞数与优先级分值，绝不覆盖运营已修改的「处理状态」
    res = _upsert_records(
        ws["base_token"],
        ws["tables"]["comments"],
        "评论ID",
        records,
        update_fields_only=["评论点赞", "优先级分值"],
    )
    return {"ok": True, "base_url": ws["base_url"], "table": TABLE_SCHEMAS["comments"]["name"], **res}


def main() -> None:
    parser = argparse.ArgumentParser(description="抖音数据同步到飞书多维表格作战室（可选增强模块）")
    sub = parser.add_subparsers(dest="action", required=True)

    sub.add_parser("status", help="检查飞书 CLI 登录状态与已绑定的作战室")

    p_init = sub.add_parser("init", help="查找或创建「大师兄·抖音商业增长作战室」三张标准表")
    p_init.add_argument("--name", default=DEFAULT_BASE_NAME, help="多维表格名称")
    p_init.add_argument("--base-token", default="", help="可选：绑定已有飞书多维表格 base_token")
    p_init.add_argument("--yes", action="store_true", help="确认在飞书云空间创建/绑定多维表格")

    for act, desc in [
        ("sync-breakdown", "同步爆款拆解 JSON 到《爆款拆解与痛点库》"),
        ("sync-audit", "同步每日涨粉快照 JSON 到《每日涨粉与作品台账》"),
        ("sync-comments", "同步评论区待办 JSON 到《评论区客户与舆情工单》"),
    ]:
        p = sub.add_parser(act, help=desc)
        p.add_argument("--input", type=Path, required=True, help="待同步的 JSON 文件路径")
        p.add_argument("--yes", action="store_true", help="确认执行飞书写入")

    args = parser.parse_args()
    try:
        if args.action == "status":
            out = cmd_status()
        elif args.action == "init":
            out = cmd_init(args.name, confirmed=args.yes, explicit_base_token=args.base_token)
        elif args.action == "sync-breakdown":
            out = cmd_sync_breakdown(args.input, confirmed=args.yes)
        elif args.action == "sync-audit":
            out = cmd_sync_audit(args.input, confirmed=args.yes)
        elif args.action == "sync-comments":
            out = cmd_sync_comments(args.input, confirmed=args.yes)
        else:
            raise ValueError(f"未知动作: {args.action}")
        print(json.dumps(out, ensure_ascii=False, indent=2))
    except FeishuSyncError as err:
        print(json.dumps({"ok": False, "error": err.message, "code": err.code}, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
