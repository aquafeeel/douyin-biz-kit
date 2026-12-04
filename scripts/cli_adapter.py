"""
抖音开放 CLI 统一适配底座（兼容 v1.0.6+ 双层网关包装与多步透传结构）
仅依赖 Python 标准库，供所有商业运营脚本与 RSI 探针复用。
"""

from __future__ import annotations

import json
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# NOTE: 日志统一输出到 stderr，确保 stdout 保持纯净的结构化 JSON 供 Agent 解析
logging.basicConfig(
    level=logging.INFO,
    format="[%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("douyin_cli_adapter")

# 只读请求遇到这些瞬时错误时允许安全重试；写操作严禁自动重试
TRANSIENT_READ_ERRORS = (
    "REQUEST_TIMEOUT",
    "PC device identity unavailable",
    "upstream failed",
    "502",
)


@dataclass
class DouyinCliError(Exception):
    """抖音 CLI 调用异常，保留错误码、LogID 与原始载荷便于排查与 RSI 诊断"""

    message: str
    code: str = "CLI_ERROR"
    log_id: str = ""
    raw_data: Any = None
    is_write_unknown: bool = False

    def __str__(self) -> str:
        suffix = f" (code={self.code}, log_id={self.log_id})" if self.log_id else f" (code={self.code})"
        return f"{self.message}{suffix}"


@dataclass
class CliResponse:
    """标准化后的 CLI 响应对象"""

    ok: bool
    payload: dict[str, Any]
    raw: dict[str, Any]
    log_id: str = ""
    wrapper_style: str = "unknown"  # double_data | single_data | http_responses | empty
    http_responses: list[dict[str, Any]] = field(default_factory=list)


def resolve_cli_binary() -> str:
    """
    解析本机 douyin-open-cli 可执行文件路径。
    优先级：环境变量 DOUYIN_OPEN_CLI_BIN -> 系统 PATH -> 官方默认安装路径。
    """
    env_bin = os.getenv("DOUYIN_OPEN_CLI_BIN", "").strip()
    if env_bin and Path(env_bin).is_file():
        return env_bin

    found = shutil.which("douyin-open-cli")
    if found:
        return found

    candidates: list[Path] = []
    if platform.system().lower() == "windows":
        local_app = os.getenv("LOCALAPPDATA", "")
        if local_app:
            candidates.append(Path(local_app) / "douyin-open-cli" / "bin" / "douyin-open-cli.exe")
    else:
        candidates.append(Path.home() / ".local" / "bin" / "douyin-open-cli")

    for path in candidates:
        if path.is_file():
            return str(path)

    raise DouyinCliError(
        message="未找到 douyin-open-cli，请先按官方安装指南安装或将其加入 PATH",
        code="CLI_NOT_FOUND",
    )


def resolve_official_skill_dir() -> Path | None:
    """定位官方配套 Skill 目录，用于 RSI 自进化文档 Diff"""
    candidates = [
        Path.home() / ".agents" / "skills" / "douyin-open-cli",
        Path.home() / ".claude" / "skills" / "douyin-open-cli",
        Path.home() / ".codex" / "skills" / "douyin-open-cli",
    ]
    for path in candidates:
        if path.is_dir() and (path / "SKILL.md").is_file():
            return path
    return None


def get_cli_version() -> str:
    """获取当前本机已安装的 douyin-open-cli 版本号"""
    binary = resolve_cli_binary()
    proc = subprocess.run(
        [binary, "--version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    match = re.search(r"(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)", output)
    if not match:
        raise DouyinCliError(message=f"无法解析 CLI 版本输出: {output}", code="VERSION_PARSE_ERROR")
    return match.group(1)


def has_cli_command(cmd_parts: list[str]) -> bool:
    """
    动态探测当前本机 douyin-open-cli 是否支持指定子命令路径（如 ['search', 'video'] 或 ['video', 'publish']）。
    用于优雅兼容 v1.0.10+ 移除 search / video upload / video publish / comment create 的变更。
    """
    binary = resolve_cli_binary()
    if not cmd_parts:
        return True
    parent = cmd_parts[:-1]
    target = cmd_parts[-1]
    try:
        proc = subprocess.run(
            [binary, *parent, "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        help_out = proc.stdout + "\n" + proc.stderr
        return bool(re.search(rf"^\s{{2,}}{re.escape(target)}\s+", help_out, re.MULTILINE))
    except (OSError, subprocess.SubprocessError):
        return False


def _extract_last_json_object(stdout_text: str) -> dict[str, Any]:
    """从 CLI stdout 中提取最后一个完整 JSON 对象，过滤前面的非 JSON 提示行"""
    text = stdout_text.strip()
    if not text:
        raise DouyinCliError(message="CLI 未返回任何输出", code="EMPTY_OUTPUT")

    # 优先尝试整段直接解析
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # 回退：从后向前找以 '{' 开头的行尝试解析
    lines = text.splitlines()
    for idx in range(len(lines) - 1, -1, -1):
        line = lines[idx].strip()
        if line.startswith("{"):
            candidate = "\n".join(lines[idx:])
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                continue

    raise DouyinCliError(
        message=f"CLI 输出非有效 JSON: {text[:300]}",
        code="INVALID_JSON_OUTPUT",
    )


def unwrap_cli_response(raw: dict[str, Any]) -> CliResponse:
    """
    统一解包 v1.0.6+ 的多种响应包装：
    1. 双层网关包装：{"ok":true, "data":{"err_no":0, "log_id":"...", "data":{...}}}
    2. 评论等多步透传：{"ok":true, "data":{"result":{...}, "http_responses":[...]}}
    3. 单层直接返回：{"ok":true, "data":{...}}
    """
    ok = bool(raw.get("ok", False))
    data = raw.get("data")
    log_id = ""

    if not ok:
        err = raw.get("error") or {}
        code = str(err.get("code") or "CLI_REQUEST_FAILED")
        msg = str(err.get("message") or "CLI 请求失败")
        if isinstance(data, dict):
            log_id = str(data.get("log_id") or data.get("logid") or "")
        # 统一识别抖音官方服务端熔断/下线（err_no=28001056）或新版本 CLI 移除命令
        if "28001056" in msg or "该能力API已下线" in msg or "unknown command" in msg:
            code = "DOUYIN_API_OFFLINE"
            msg = (
                "抖音官方服务端或当前版本 CLI 已临时下线该接口（v1.0.12 紧急收口），并非本工具箱故障。"
                "请等待抖音官方重新开放，或运行「体检一下抖音工具箱」关注云端哨兵恢复通知。"
                f"（原始返回: {msg}）"
            )
        raise DouyinCliError(
            message=msg,
            code=code,
            log_id=log_id,
            raw_data=data,
            is_write_unknown=(code == "WRITE_OUTCOME_UNKNOWN"),
        )

    if not isinstance(data, dict):
        return CliResponse(ok=True, payload={}, raw=raw, wrapper_style="empty")

    log_id = str(data.get("log_id") or data.get("logid") or "")

    # 检查外层 err_no 业务错误（部分网关即使 HTTP 200 且 ok=true 也可能携带非 0 err_no）
    if "err_no" in data and data["err_no"] not in (0, None):
        err_msg = str(data.get("err_msg") or f"服务端业务错误 err_no={data['err_no']}")
        raise DouyinCliError(
            message=err_msg,
            code=f"ERR_NO_{data['err_no']}",
            log_id=log_id,
            raw_data=data,
        )

    # 情况 A：多步透传结构（典型如 comment list / comment reply-list）
    if "http_responses" in data:
        http_resps = data.get("http_responses") or []
        result_obj = data.get("result")
        payload: dict[str, Any] = {}
        if isinstance(result_obj, dict) and result_obj:
            payload = result_obj.get("data") if isinstance(result_obj.get("data"), dict) else result_obj
        # 若 result 为空或缺少业务字段，从最后一条 http_responses 的 body 中提取
        if not payload and isinstance(http_resps, list):
            for resp_item in reversed(http_resps):
                body = resp_item.get("body") if isinstance(resp_item, dict) else None
                if isinstance(body, str):
                    try:
                        body = json.loads(body)
                    except json.JSONDecodeError:
                        continue
                if isinstance(body, dict):
                    if isinstance(body.get("data"), dict):
                        payload = body["data"]
                        log_id = log_id or str(body.get("log_id") or "")
                        break
                    payload = body
                    break
        return CliResponse(
            ok=True,
            payload=payload,
            raw=raw,
            log_id=log_id,
            wrapper_style="http_responses",
            http_responses=http_resps if isinstance(http_resps, list) else [],
        )

    # 情况 B：双层网关包装（v1.0.6 绝大多数接口）
    if "err_no" in data and isinstance(data.get("data"), dict):
        inner = data["data"]
        # 校验内层 BaseResp（avatar 系列接口常见）
        base_resp = inner.get("BaseResp")
        if isinstance(base_resp, dict) and base_resp.get("StatusCode") not in (0, None):
            raise DouyinCliError(
                message=str(base_resp.get("StatusMessage") or "接口返回非零 BaseResp.StatusCode"),
                code=f"BASE_RESP_{base_resp.get('StatusCode')}",
                log_id=log_id,
                raw_data=inner,
            )
        return CliResponse(
            ok=True,
            payload=inner,
            raw=raw,
            log_id=log_id,
            wrapper_style="double_data",
        )

    # 情况 C：单层直接对象
    return CliResponse(
        ok=True,
        payload=data,
        raw=raw,
        log_id=log_id,
        wrapper_style="single_data",
    )


def run_cli(
    args: list[str],
    *,
    data_payload: dict[str, Any] | None = None,
    timeout: int = 120,
    is_write: bool = False,
    max_read_retries: int = 2,
) -> CliResponse:
    """
    执行 douyin-open-cli 子命令并统一解包。
    - Windows 下若传入 data_payload，自动写入无 BOM UTF-8 临时文件并通过 --data @FILE 传递，避免 PowerShell 引号转义地狱。
    - 写操作（is_write=True 或 args 含 --yes）严禁自动重试，避免重复投稿/重复发评。
    """
    binary = resolve_cli_binary()
    is_write_op = is_write or ("--yes" in args)
    retries = 0 if is_write_op else max(0, max_read_retries)

    temp_file_path: Path | None = None
    cmd = [binary, *args]

    try:
        if data_payload is not None:
            fd, tmp_name = tempfile.mkstemp(prefix="dy_cli_", suffix=".json")
            os.close(fd)
            temp_file_path = Path(tmp_name)
            temp_file_path.write_text(
                json.dumps(data_payload, ensure_ascii=False),
                encoding="utf-8",
            )
            cmd.extend(["--data", f"@{temp_file_path}"])

        last_err: DouyinCliError | None = None
        for attempt in range(retries + 1):
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout,
                )
            except subprocess.TimeoutExpired as exc:
                err = DouyinCliError(
                    message=f"命令执行超过 {timeout}s 超时: {' '.join(args[:3])}",
                    code="SUBPROCESS_TIMEOUT",
                    is_write_unknown=is_write_op,
                )
                if is_write_op or attempt >= retries:
                    raise err from exc
                logger.warning("只读命令超时，第 %d 次重试...", attempt + 1)
                time.sleep(1.5 * (attempt + 1))
                continue

            try:
                raw = _extract_last_json_object(proc.stdout)
                return unwrap_cli_response(raw)
            except DouyinCliError as err:
                last_err = err
                err_text = f"{err.code} {err.message}"
                is_transient = any(token in err_text for token in TRANSIENT_READ_ERRORS)
                if (not is_write_op) and is_transient and attempt < retries:
                    logger.warning("命中只读瞬时错误 (%s)，第 %d 次重试...", err.code, attempt + 1)
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise

        if last_err is not None:
            raise last_err
        raise DouyinCliError(message="未知执行异常", code="UNKNOWN_ERROR")
    finally:
        if temp_file_path and temp_file_path.exists():
            try:
                temp_file_path.unlink()
            except OSError:
                pass


def extract_video_id(raw_input: str) -> str:
    """
    从分享口令、v.douyin.com 短链、网页链接或纯数字中提取抖音作品 ID。
    短链通过 HEAD 不跟跳转读取 Location，避免下载整页 HTML。
    """
    text = raw_input.strip()
    if re.fullmatch(r"\d{15,22}", text):
        return text

    patterns = (
        r"/(?:video|note|share/video|share/note)/(\d{15,22})",
        r"modal_id=(\d{15,22})",
    )
    for pat in patterns:
        match = re.search(pat, text)
        if match:
            return match.group(1)

    url_match = re.search(r"https?://[^\s，。！？\"'<>]+", text)
    if not url_match:
        raise DouyinCliError(message=f"无法从输入中识别链接或作品 ID: {text[:80]}", code="INVALID_VIDEO_INPUT")

    url = url_match.group(0)

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
            return None

    opener = urllib.request.build_opener(_NoRedirect())
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    location = ""
    try:
        with opener.open(req, timeout=15) as resp:
            location = resp.headers.get("Location", "")
    except urllib.error.HTTPError as exc:
        location = exc.headers.get("Location", "") if exc.headers else ""
    except urllib.error.URLError as exc:
        raise DouyinCliError(message=f"解析短链失败: {exc}", code="SHORTLINK_RESOLVE_FAILED") from exc

    for pat in patterns:
        match = re.search(pat, location)
        if match:
            return match.group(1)

    raise DouyinCliError(
        message=f"短链跳转地址中未找到作品 ID (Location={location[:120]})",
        code="VIDEO_ID_NOT_FOUND",
    )


def batch_video_get(video_ids: list[str], chunk_size: int = 20) -> dict[str, dict[str, Any]]:
    """
    批量调用 video get（官方上限每批 20 个 ID），返回 {video_id_str: video_obj}。
    常用于补齐 search image-text 缺失的互动计数与发布时间。
    """
    clean_ids: list[int] = []
    seen: set[int] = set()
    for vid in video_ids:
        vid_str = str(vid).strip()
        if vid_str.isdigit():
            val = int(vid_str)
            if val not in seen:
                seen.add(val)
                clean_ids.append(val)

    merged: dict[str, dict[str, Any]] = {}
    for start in range(0, len(clean_ids), chunk_size):
        batch = clean_ids[start : start + chunk_size]
        resp = run_cli(["video", "get"], data_payload={"VideoIds": batch})
        video_info = resp.payload.get("VideoInfo") or {}
        if isinstance(video_info, dict):
            for k, v in video_info.items():
                if isinstance(v, dict):
                    merged[str(k)] = v
    return merged


def strip_screenshot_urls(high_quality_text: str) -> str:
    """
    去除 high_quality_text 中夹杂的画面截图长 URL，以便准确统计口播/文案字数。
    """
    if not high_quality_text:
        return ""
    cleaned = re.sub(r"https?://\S+", "", high_quality_text)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()
