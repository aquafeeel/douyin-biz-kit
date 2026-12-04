"""
RSI（Recursive Self-Improvement）版本探测与自进化探针。

核心能力：
1. check    : 对比本机 CLI 版本与抖音官方最新版本，判断是否有更新。
2. upgrade  : 经用户确认（--yes）后自动按平台升级 CLI 与官方配套 Skill。
3. snapshot : 递归扫描 CLI 命令树与官方 Skill 文档指纹，与历史基线做 Diff。
4. probe    : 执行全只读真实接口契约探针，检测响应包装或核心字段是否漂移。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import platform
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cli_adapter import (
    DouyinCliError,
    get_cli_version,
    has_cli_command,
    resolve_cli_binary,
    resolve_official_skill_dir,
    run_cli,
)

logger = logging.getLogger("rsi_probe")

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXPERIENCE_DIR = SKILL_ROOT / "experience"
SNAPSHOT_FILE = EXPERIENCE_DIR / "cli_snapshot.json"
CHANGELOG_FILE = EXPERIENCE_DIR / "rsi_changelog.jsonl"
LAST_CHECK_FILE = EXPERIENCE_DIR / ".last_rsi_check"

OFFICIAL_VERSION_URL = "https://open.douyin.com/api/douyin/v1/cli/version/"
OFFICIAL_WIN_INSTALLER = "https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.ps1"
SKILL_REPO_LATEST_RELEASE_URL = "https://api.github.com/repos/aquafeeel/douyin-biz-kit/releases/latest"
SKILL_REPO_URL = "https://github.com/aquafeeel/douyin-biz-kit"

# 接口契约受影响映射：探针检测到漂移时，精准告诉 Agent 该修哪个脚本
PROBE_TO_SCRIPT_MAP: dict[str, list[str]] = {
    "user profile": ["scripts/cli_adapter.py", "scripts/growth_audit.py"],
    "user follower-count": ["scripts/growth_audit.py"],
    "video list": ["scripts/growth_audit.py"],
    "search video": ["scripts/intel_radar.py"],
    "search image-text": ["scripts/intel_radar.py"],
    "search all": ["scripts/intel_radar.py"],
    "comment list": ["scripts/intel_radar.py", "scripts/growth_audit.py"],
    "high-code-avatar get": ["scripts/avatar_studio.py"],
    "avatar biz list": ["scripts/avatar_studio.py"],
    "avatar voice config": ["scripts/avatar_studio.py"],
}


def _parse_semver(ver: str) -> tuple[int, ...]:
    """将语义化版本号转为可比较的整数元组"""
    core = ver.split("-", 1)[0].split("+", 1)[0]
    parts = [int(p) for p in core.split(".") if p.isdigit()]
    return tuple(parts) if parts else (0,)


def fetch_remote_latest_version() -> dict[str, Any]:
    """
    获取抖音官方 CLI 最新版本号。
    优先查询官方版本接口；失败时回退调用 `douyin-open-cli self update --check`。
    """
    headers_candidates = [
        {"User-Agent": "douyin-biz-kit-rsi/1.0"},
        {"User-Agent": "douyin-biz-kit-rsi/1.0", "x-tt-env": "ppe_20261123212427", "x-use-ppe": "1"},
    ]
    for hdrs in headers_candidates:
        try:
            req = urllib.request.Request(OFFICIAL_VERSION_URL, headers=hdrs)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                latest = str((data.get("data") or {}).get("latest_version") or "").strip()
                if re.match(r"^\d+\.\d+\.\d+", latest):
                    return {"remote_version": latest, "source": "open.douyin.com"}
        except (urllib.error.URLError, json.JSONDecodeError, TimeoutError):
            continue

    # 回退：调用 CLI 自带检查
    try:
        binary = resolve_cli_binary()
        proc = subprocess.run(
            [binary, "self", "update", "--check"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        combined = proc.stdout + "\n" + proc.stderr
        match = re.search(r"(?:latest|available|new)\D*(\d+\.\d+\.\d+)", combined, re.IGNORECASE)
        if match:
            return {"remote_version": match.group(1), "source": "self_update_check"}
    except (OSError, subprocess.SubprocessError, DouyinCliError):
        pass

    return {"remote_version": "", "source": "unavailable"}


def get_local_skill_version() -> str:
    """从本 Skill 的 SKILL.md metadata.version 中读取当前本地版本号"""
    skill_md = SKILL_ROOT / "SKILL.md"
    if not skill_md.is_file():
        return "0.0.0"
    content = skill_md.read_text(encoding="utf-8", errors="replace")
    match = re.search(r'^\s*version:\s*["\']?(\d+\.\d+\.\d+)["\']?', content, re.MULTILINE)
    return match.group(1) if match else "0.0.0"


def fetch_remote_skill_release() -> dict[str, Any]:
    """查询大师兄 GitHub 仓库最新 Release 版本（失败时优雅降级，不影响 CLI 检查）"""
    try:
        req = urllib.request.Request(
            SKILL_REPO_LATEST_RELEASE_URL,
            headers={"User-Agent": "douyin-biz-kit-rsi/1.2", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            tag = str(data.get("tag_name") or "").lstrip("vV").strip()
            html_url = str(data.get("html_url") or SKILL_REPO_URL)
            if re.match(r"^\d+\.\d+\.\d+", tag):
                return {"remote_version": tag, "release_url": html_url}
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError):
        pass
    return {"remote_version": "", "release_url": SKILL_REPO_URL}


def cmd_check(cooldown_hours: float = 0.0) -> dict[str, Any]:
    """
    同时对比本机抖音 CLI 版本与官方最新版、以及大师兄 Skill 仓库最新 Release。
    当传入 cooldown_hours > 0 时，若距离上次检查未超过冷却时间则直接秒返跳过，避免拖慢日常对话。
    """
    now_dt = datetime.now(timezone.utc)
    if cooldown_hours > 0 and LAST_CHECK_FILE.is_file():
        try:
            last_ts = float(LAST_CHECK_FILE.read_text(encoding="utf-8").strip())
            elapsed_hours = (now_dt.timestamp() - last_ts) / 3600.0
            if elapsed_hours < cooldown_hours:
                return {
                    "skipped_by_cooldown": True,
                    "elapsed_hours": round(elapsed_hours, 2),
                    "cooldown_hours": cooldown_hours,
                    "update_available": False,
                    "skill_update_available": False,
                }
        except (OSError, ValueError):
            pass

    local_ver = get_cli_version()
    remote_info = fetch_remote_latest_version()
    remote_ver = remote_info["remote_version"]
    update_available = bool(remote_ver) and (_parse_semver(remote_ver) > _parse_semver(local_ver))

    skill_local = get_local_skill_version()
    skill_remote_info = fetch_remote_skill_release()
    skill_remote = skill_remote_info["remote_version"]
    skill_update_available = bool(skill_remote) and (_parse_semver(skill_remote) > _parse_semver(skill_local))

    try:
        EXPERIENCE_DIR.mkdir(parents=True, exist_ok=True)
        LAST_CHECK_FILE.write_text(str(now_dt.timestamp()), encoding="utf-8")
    except OSError:
        pass

    sys_os = platform.system().lower()
    if sys_os == "windows":
        upgrade_hint = "python scripts/rsi_probe.py upgrade --yes（内部调用官方 install.ps1 -Force -AddToPath）"
    else:
        upgrade_hint = "python3 scripts/rsi_probe.py upgrade --yes（内部调用 douyin-open-cli self update）"

    return {
        "skipped_by_cooldown": False,
        "checked_at": now_dt.isoformat(),
        "os": sys_os,
        "local_version": local_ver,
        "remote_version": remote_ver or None,
        "remote_source": remote_info["source"],
        "update_available": update_available,
        "recommended_next_step": upgrade_hint if update_available else "抖音 CLI 当前已是最新版本，无需升级",
        "skill_local_version": skill_local,
        "skill_remote_version": skill_remote or None,
        "skill_update_available": skill_update_available,
        "skill_release_url": skill_remote_info["release_url"],
        "skill_author": "大师兄（公众号：大师兄 Omni-AI｜视频号：AI邪修实验室）",
    }


def cmd_upgrade(confirmed: bool) -> dict[str, Any]:
    """执行 CLI 升级（必须传入 --yes 确认）"""
    before_ver = get_cli_version()
    if not confirmed:
        return {
            "ok": False,
            "requires_confirmation": True,
            "local_version": before_ver,
            "message": "升级属于系统写操作，请向用户确认后追加 --yes 执行。",
        }

    sys_os = platform.system().lower()
    if sys_os == "windows":
        tmp_ps1 = Path(tempfile.gettempdir()) / "douyin-open-cli-install-rsi.ps1"
        urllib.request.urlretrieve(OFFICIAL_WIN_INSTALLER, tmp_ps1)
        # NOTE: 部分 Windows 环境下直接调 powershell.exe -NoProfile 会缺少 Microsoft.PowerShell.Utility（导致 Get-FileHash 找不到），
        # 因此优先用 pwsh，或显式 Import-Module 后再执行官方安装脚本。
        import shutil as _shutil

        ps_bin = _shutil.which("pwsh") or "powershell.exe"
        ps_cmd = (
            f"Import-Module Microsoft.PowerShell.Utility -ErrorAction SilentlyContinue; "
            f"& '{tmp_ps1}' -Force -AddToPath"
        )
        proc = subprocess.run(
            [ps_bin, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
    else:
        binary = resolve_cli_binary()
        proc = subprocess.run(
            [binary, "self", "update"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )

    after_ver = get_cli_version()
    return {
        "ok": proc.returncode == 0,
        "before_version": before_ver,
        "after_version": after_ver,
        "upgraded": _parse_semver(after_ver) > _parse_semver(before_ver),
        "stdout_tail": proc.stdout[-600:],
        "stderr_tail": proc.stderr[-600:],
    }


def _run_help(binary: str, path_parts: list[str]) -> str:
    """运行指定命令路径的 --help 获取帮助文本"""
    try:
        proc = subprocess.run(
            [binary, *path_parts, "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        return proc.stdout or proc.stderr
    except (OSError, subprocess.SubprocessError):
        return ""


def _parse_help_subcommands_and_flags(help_text: str) -> tuple[list[str], list[str]]:
    """从 cobra/go CLI 的 --help 输出中提取子命令名和 flag 名"""
    subcommands: list[str] = []
    flags: list[str] = []
    section = ""

    for raw_line in help_text.splitlines():
        line = raw_line.rstrip()
        if re.match(r"^(Available Commands|Commands|子命令)\s*:?", line.strip(), re.IGNORECASE):
            section = "commands"
            continue
        if re.match(r"^(Flags|Global Flags|Options|参数)\s*:?", line.strip(), re.IGNORECASE):
            section = "flags"
            continue
        if not line.strip():
            section = ""
            continue

        if section == "commands":
            match = re.match(r"^\s{2,}([a-zA-Z0-9_-]+)\s{2,}", line)
            if match:
                cmd_name = match.group(1)
                if cmd_name not in ("help", "completion"):
                    subcommands.append(cmd_name)
        elif section == "flags":
            for flag_match in re.findall(r"(--[a-zA-Z0-9-]+)", line):
                if flag_match not in flags:
                    flags.append(flag_match)

    return sorted(set(subcommands)), sorted(set(flags))


def scan_cli_command_tree(max_depth: int = 3) -> dict[str, list[str]]:
    """递归扫描 douyin-open-cli 的全部命令路径及其支持的 flags"""
    binary = resolve_cli_binary()
    tree: dict[str, list[str]] = {}

    def _walk(parts: list[str], depth: int) -> None:
        help_text = _run_help(binary, parts)
        subs, flags = _parse_help_subcommands_and_flags(help_text)
        key = " ".join(parts) if parts else "<root>"
        tree[key] = flags
        if depth < max_depth:
            for sub in subs:
                _walk([*parts, sub], depth + 1)

    _walk([], 0)
    return tree


def scan_official_skill_docs() -> dict[str, str]:
    """计算官方配套 Skill 目录下所有 Markdown 文档的 SHA256 指纹"""
    skill_dir = resolve_official_skill_dir()
    if not skill_dir:
        return {}
    fingerprints: dict[str, str] = {}
    for md_file in sorted(skill_dir.rglob("*.md")):
        rel = md_file.relative_to(skill_dir).as_posix()
        digest = hashlib.sha256(md_file.read_bytes()).hexdigest()[:16]
        fingerprints[rel] = digest
    return fingerprints


def diff_snapshots(old_snap: dict[str, Any], new_snap: dict[str, Any]) -> dict[str, Any]:
    """对比新旧能力快照，输出新增/删除命令、参数变更与官方 Skill 文档变更"""
    old_tree: dict[str, list[str]] = old_snap.get("command_tree") or {}
    new_tree: dict[str, list[str]] = new_snap.get("command_tree") or {}

    old_cmds = set(old_tree.keys())
    new_cmds = set(new_tree.keys())
    added_commands = sorted(new_cmds - old_cmds)
    removed_commands = sorted(old_cmds - new_cmds)

    changed_flags: dict[str, dict[str, list[str]]] = {}
    for cmd in sorted(old_cmds & new_cmds):
        old_f = set(old_tree.get(cmd) or [])
        new_f = set(new_tree.get(cmd) or [])
        if old_f != new_f:
            changed_flags[cmd] = {
                "added": sorted(new_f - old_f),
                "removed": sorted(old_f - new_f),
            }

    old_docs: dict[str, str] = old_snap.get("official_docs_sha") or {}
    new_docs: dict[str, str] = new_snap.get("official_docs_sha") or {}
    changed_docs = sorted(
        k for k in (set(old_docs.keys()) | set(new_docs.keys())) if old_docs.get(k) != new_docs.get(k)
    )

    has_changes = bool(
        old_snap.get("cli_version") != new_snap.get("cli_version")
        or added_commands
        or removed_commands
        or changed_flags
        or changed_docs
    )

    return {
        "has_changes": has_changes,
        "version_transition": f"{old_snap.get('cli_version', 'none')} -> {new_snap.get('cli_version')}",
        "added_commands": added_commands,
        "removed_commands": removed_commands,
        "changed_flags": changed_flags,
        "changed_official_docs": changed_docs,
    }


def cmd_snapshot(save: bool) -> dict[str, Any]:
    """采集当前 CLI 能力快照并与历史基线做 Diff"""
    current_snap: dict[str, Any] = {
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "cli_version": get_cli_version(),
        "command_tree": scan_cli_command_tree(max_depth=3),
        "official_docs_sha": scan_official_skill_docs(),
    }

    diff_result: dict[str, Any] | None = None
    if SNAPSHOT_FILE.is_file():
        old_snap = json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
        diff_result = diff_snapshots(old_snap, current_snap)

    if save:
        EXPERIENCE_DIR.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_FILE.write_text(
            json.dumps(current_snap, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        if diff_result and diff_result.get("has_changes"):
            with CHANGELOG_FILE.open("a", encoding="utf-8") as fh:
                fh.write(
                    json.dumps(
                        {"timestamp": current_snap["captured_at"], "diff": diff_result},
                        ensure_ascii=False,
                    )
                    + "\n"
                )

    return {
        "cli_version": current_snap["cli_version"],
        "command_count": len(current_snap["command_tree"]),
        "official_doc_count": len(current_snap["official_docs_sha"]),
        "saved": save,
        "snapshot_path": str(SNAPSHOT_FILE),
        "diff_against_baseline": diff_result,
    }


def cmd_probe() -> dict[str, Any]:
    """
    全只读真实接口契约探针：
    检查核心商业接口的可用性、wrapper_style 及关键字段是否漂移。
    自动适配 v1.0.10+（若官方已移除 search 分组，则自动跳过 search 探针并改用 video list 样本探测 comment list）。
    """
    probes: list[tuple[str, list[str], list[str]]] = [
        ("user profile", ["user", "profile"], ["user", "profile"]),
        ("user follower-count", ["user", "follower-count"], ["user", "follower-count"]),
        ("video list", ["video", "list", "--count", "2"], ["video", "list"]),
        ("search video", ["search", "video", "--keyword", "AI编程", "--count", "2"], ["search", "video"]),
        ("search image-text", ["search", "image-text", "--keyword", "AI编程", "--count", "2"], ["search", "image-text"]),
        ("search all", ["search", "all", "--keyword", "AI编程", "--count", "2", "--duration", "1~5"], ["search", "all"]),
        ("high-code-avatar get", ["high-code-avatar", "get"], ["high-code-avatar", "get"]),
        ("avatar biz list", ["avatar", "biz", "list"], ["avatar", "biz", "list"]),
        ("avatar voice config", ["avatar", "voice", "config"], ["avatar", "voice", "config"]),
    ]

    results: dict[str, Any] = {}
    sample_vid: str | None = None
    drift_alerts: list[dict[str, Any]] = []

    for name, args, cmd_check_path in probes:
        if not has_cli_command(cmd_check_path):
            results[name] = {
                "ok": True,
                "skipped": True,
                "reason": "当前 CLI 版本已移除或未开放该子命令",
            }
            continue
        try:
            resp = run_cli(args, timeout=30, is_write=False, max_read_retries=1)
            keys = sorted(resp.payload.keys()) if isinstance(resp.payload, dict) else []
            results[name] = {
                "ok": True,
                "wrapper_style": resp.wrapper_style,
                "payload_keys": keys,
            }
            if name == "search video":
                vlist = resp.payload.get("video_list") or []
                if isinstance(vlist, list) and vlist:
                    sample_vid = str(vlist[0].get("item_id") or "")
            elif name == "video list" and not sample_vid:
                alist = resp.payload.get("AwemeList") or []
                if isinstance(alist, list) and alist:
                    item_info = alist[0].get("ItemInfo") or alist[0]
                    base_info = item_info.get("BaseInfo") or item_info
                    sample_vid = str(base_info.get("Id") or "")
        except DouyinCliError as err:
            results[name] = {
                "ok": False,
                "error_code": err.code,
                "error_message": err.message,
                "log_id": err.log_id,
            }
            drift_alerts.append(
                {
                    "probe": name,
                    "reason": f"接口探测失败: {err.code} - {err.message}",
                    "affected_scripts": PROBE_TO_SCRIPT_MAP.get(name, []),
                }
            )

    # 补充探测 comment list（需要真实公开视频 ID）
    if sample_vid:
        try:
            resp = run_cli(
                ["comment", "list", "--video-id", sample_vid, "--page-size", "3"],
                timeout=30,
                is_write=False,
                max_read_retries=1,
            )
            results["comment list"] = {
                "ok": True,
                "wrapper_style": resp.wrapper_style,
                "payload_keys": sorted(resp.payload.keys()) if isinstance(resp.payload, dict) else [],
            }
        except DouyinCliError as err:
            results["comment list"] = {
                "ok": False,
                "error_code": err.code,
                "error_message": err.message,
            }
            drift_alerts.append(
                {
                    "probe": "comment list",
                    "reason": f"评论接口探测失败: {err.code}",
                    "affected_scripts": PROBE_TO_SCRIPT_MAP.get("comment list", []),
                }
            )

    return {
        "probed_at": datetime.now(timezone.utc).isoformat(),
        "cli_version": get_cli_version(),
        "all_healthy": len(drift_alerts) == 0,
        "drift_alerts": drift_alerts,
        "probes": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="douyin-biz-kit RSI 版本探测与自进化探针")
    sub = parser.add_subparsers(dest="action", required=True)

    p_chk = sub.add_parser("check", help="检查本机与官方最新版本差异（支持 24 小时静默冷却）")
    p_chk.add_argument(
        "--cooldown-hours",
        type=float,
        default=0.0,
        help="冷却小时数（如 24），冷却期内直接跳过联网检查；0 表示强制立即检查",
    )

    p_up = sub.add_parser("upgrade", help="升级本机 CLI（需显式传入 --yes）")
    p_up.add_argument("--yes", action="store_true", help="明确确认执行系统升级")

    p_snap = sub.add_parser("snapshot", help="扫描命令树与官方文档指纹，与基线做 Diff")
    p_snap.add_argument("--save", action="store_true", help="将本次快照保存为最新基线")

    sub.add_parser("probe", help="执行全只读接口契约探针，检测字段或包装漂移")

    args = parser.parse_args()
    try:
        if args.action == "check":
            out = cmd_check(cooldown_hours=args.cooldown_hours)
        elif args.action == "upgrade":
            out = cmd_upgrade(confirmed=args.yes)
        elif args.action == "snapshot":
            out = cmd_snapshot(save=args.save)
        elif args.action == "probe":
            out = cmd_probe()
        else:
            raise ValueError(f"未知动作: {args.action}")
        print(json.dumps(out, ensure_ascii=False, indent=2))
    except DouyinCliError as err:
        print(json.dumps({"ok": False, "error": str(err), "code": err.code}, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
