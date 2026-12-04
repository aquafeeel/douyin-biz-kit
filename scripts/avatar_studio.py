"""
闭环四：私域变现分身工坊与音色克隆辅助（avatar_studio.py）

子命令：
1. status             : 一站式只读体检（分身场景开通状态、在线人设、自建代码部署进度、音色状态）。
2. pull-template      : 从 high-code-avatar get 下载并解压官方 Node.js 18 模板。
3. generate-biz-agent : 基于声明式商业配置 JSON，生成合规的商业变现 agent.js
                        （支持橱窗商品卡 product、服务卡 service_card、小程序卡 microapp_card、作品导流卡 aweme_video）。
4. verify-and-pack    : 本地拉起 server.js 跑官方 check-runtime.mjs 验收，通过后按白名单打包合规 ZIP（≤20MB，严禁含 node_modules/密钥）。
5. voice-prep         : 拉取官方录音台词，并用 ffmpeg 从视频/音频中提取或转码 ≤8MB 的清晰人声 mp3。
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from cli_adapter import DouyinCliError, run_cli

logger = logging.getLogger("avatar_studio")

# 官方允许打入自建分身 ZIP 根目录的白名单文件后缀/名称（严禁包含 node_modules、.env、日志）
PACK_WHITELIST_FILES = {
    "agent.js",
    "avatar.json",
    "card-examples.js",
    "cards.js",
    "check-runtime.mjs",
    "package.json",
    "README.md",
    "server.js",
    "biz-config.json",
}
MAX_ZIP_BYTES = 20 * 1024 * 1024
MAX_VOICE_BYTES = 8 * 1024 * 1024


def cmd_status() -> dict[str, Any]:
    """一站式只读查询分身全貌状态"""
    result: dict[str, Any] = {}
    for key, args in [
        ("biz", ["avatar", "biz", "list"]),
        ("profile", ["avatar", "profile", "get"]),
        ("high_code", ["high-code-avatar", "get"]),
        ("voice", ["avatar", "voice", "query"]),
    ]:
        try:
            resp = run_cli(args, timeout=25)
            payload = resp.payload
            # 脱敏：隐藏音色内部 ID，遵循官方 Skill 规范
            if key == "voice" and isinstance(payload, dict):
                payload = {
                    k: v for k, v in payload.items() if k not in ("voice_id", "voice_ids", "voice_type")
                }
            result[key] = {"ok": True, "data": payload}
        except DouyinCliError as err:
            result[key] = {"ok": False, "code": err.code, "message": err.message}

    biz_data = (result["biz"].get("data") or {}) if result["biz"].get("ok") else {}
    active_scenes = biz_data.get("BizIdList") or []
    external_scenes = set(biz_data.get("ExternalBizIdList") or [])
    scene_map = {"comment": "评论区", "format": "AI 聊天", "im_doppe_single_chat": "私聊"}
    readable_scenes = [
        {
            "scene": scene_map.get(s, s),
            "biz_id": s,
            "runtime": "自己写代码定制" if s in external_scenes else "官方托管",
        }
        for s in active_scenes
    ]

    return {
        "active_scenes_summary": readable_scenes,
        "details": result,
    }


def cmd_pull_template(out_dir: Path) -> dict[str, Any]:
    """下载并解压官方最新 Node.js 18 自建分身工程模板"""
    resp = run_cli(["high-code-avatar", "get"], timeout=30)
    tpl_url = str(resp.payload.get("TemplateCodeURL") or "")
    if not tpl_url:
        raise DouyinCliError(message="未从 high-code-avatar get 获取到 TemplateCodeURL", code="NO_TEMPLATE_URL")

    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / "_official_template.zip"
    urllib.request.urlretrieve(tpl_url, zip_path)

    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(out_dir)
    zip_path.unlink(missing_ok=True)

    files = sorted(p.name for p in out_dir.iterdir() if p.is_file())
    return {
        "ok": True,
        "project_dir": str(out_dir.resolve()),
        "files": files,
    }


def cmd_generate_biz_agent(project_dir: Path, config_path: Path) -> dict[str, Any]:
    """
    根据商业配置 JSON 生成合规的零模型/规则驱动商业变现 agent.js。
    支持在 chat / single_chat 中按关键词触发：
    - 个人橱窗商品卡 (product, product_type=2)
    - 服务卡 (service_card)
    - 小程序卡 (microapp_card)
    - 抖音作品导流卡 (aweme_video)
    """
    if not project_dir.is_dir() or not (project_dir / "cards.js").is_file():
        raise DouyinCliError(
            message=f"目标目录不是有效的官方分身模板目录（缺少 cards.js），请先执行 pull-template: {project_dir}",
            code="INVALID_PROJECT_DIR",
        )
    cfg = json.loads(config_path.read_text(encoding="utf-8"))

    # 将商业配置复制到项目内，供生成的 agent.js 直接读取，避免代码拼接转义问题
    dst_cfg = project_dir / "biz-config.json"
    dst_cfg.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    agent_code = """// 由 douyin-biz-kit 自动生成的商业变现自建分身（零密钥、规则路由 + 官方卡片规范）
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BIZ = JSON.parse(fs.readFileSync(path.join(__dirname, "biz-config.json"), "utf-8"));

function messageText(request) {
  const value = request?.message?.content?.content;
  return typeof value === "string" ? value.trim().slice(0, 1024) : "";
}

function hasHistory(request) {
  const history = request?.chat_context?.message_context;
  return Array.isArray(history) && history.some(m => m?.role === 2 && m?.content?.content);
}

function matchRule(text) {
  const rules = Array.isArray(BIZ.rules) ? BIZ.rules : [];
  for (const rule of rules) {
    const keywords = Array.isArray(rule.keywords) ? rule.keywords : [];
    if (keywords.some(kw => kw && text.includes(kw))) {
      return rule;
    }
  }
  return null;
}

async function* emitRuleResponse(rule, signal) {
  if (signal?.aborted) return;
  if (rule.reply_text) {
    yield rule.reply_text;
  }
  if (Array.isArray(rule.cards)) {
    for (const card of rule.cards) {
      if (signal?.aborted) return;
      yield card;
    }
  }
}

export async function* chat(request, signal) {
  if (signal?.aborted) return;
  const text = messageText(request);
  const matched = matchRule(text);
  if (matched) {
    yield* emitRuleResponse(matched, signal);
    return;
  }
  yield BIZ.fallback_reply || `你好，我是${BIZ.brand_name || "品牌"}的 AI 助手，请点击下方推荐问题或直接告诉我你的需求。`;
}

export async function* single_chat(request, signal) {
  if (signal?.aborted) return;
  const text = messageText(request);
  const matched = matchRule(text);
  if (matched) {
    yield* emitRuleResponse(matched, signal);
    return;
  }
  yield BIZ.private_fallback_reply || BIZ.fallback_reply || `我在呢！关于${BIZ.brand_name || "我们"}的产品或服务，直接说关键词我发你对应链接。`;
}

export async function* onboarding(request, signal) {
  if (signal?.aborted) return;
  if (hasHistory(request) && BIZ.returning_onboarding) {
    yield BIZ.returning_onboarding;
    return;
  }
  yield BIZ.first_onboarding || `欢迎来到${BIZ.brand_name || "这里"}！我是 AI 分身，可以直接咨询产品、价格或预约服务。`;
}

export async function suggestions(request, signal) {
  if (signal?.aborted) throw new Error("request canceled");
  const list = Array.isArray(BIZ.suggestions) ? BIZ.suggestions : [];
  return list.filter(item => typeof item === "string" && item.trim()).slice(0, 3);
}

export async function comment(request, signal) {
  if (signal?.aborted) throw new Error("request canceled");
  const text = request?.comment_info?.comment_content?.content;
  if (typeof text !== "string" || !/[\\p{L}\\p{N}]/u.test(text)) return null;

  // 高风险/负评/敏感词强制跳过，交由人工处理（内置口语变体正则兜底 + 用户自定义词表）
  const builtInRiskRegex = /骗|假货|假的|智商税|割韭菜|维权|举报|投诉|315|差评|避雷|踩雷|垃圾|退钱|退款|翻车|侵权|版权|起诉|律师|报价|合同|商务|加v|加微/i;
  if (builtInRiskRegex.test(text)) return null;

  const skipWords = Array.isArray(BIZ.comment_skip_keywords) ? BIZ.comment_skip_keywords : [];
  if (skipWords.some(w => w && text.includes(w))) return null;

  const matched = matchRule(text);
  if (matched && matched.comment_reply) return matched.comment_reply;

  if (/[?？]|怎么|多少|链接|在哪/.test(text)) {
    return BIZ.comment_inquiry_reply || "感谢咨询！具体资料和入口可以直接私信或点我头像进 AI 聊天窗领取～";
  }
  return BIZ.comment_default_reply || "感谢支持！有任何问题欢迎随时交流～";
}
"""
    agent_path = project_dir / "agent.js"
    agent_path.write_text(agent_code, encoding="utf-8")

    return {
        "ok": True,
        "agent_path": str(agent_path.resolve()),
        "config_path": str(dst_cfg.resolve()),
        "rules_count": len(cfg.get("rules") or []),
        "next_step": f"请运行 verify-and-pack --project-dir \"{project_dir}\" 做本地运行时验收并打包 ZIP。",
    }


def _validate_biz_cards(project_dir: Path, allow_placeholder: bool) -> list[str]:
    """
    校验 biz-config.json 中的商业卡片字段是否合法，防止带占位符/死链/非正整数 ID 的废包上线后炸 INVALID_CARD。
    返回告警列表；若未传 allow_placeholder 且存在致命问题则直接抛出异常阻断打包。
    """
    cfg_path = project_dir / "biz-config.json"
    if not cfg_path.is_file():
        return []

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    for idx, rule in enumerate(cfg.get("rules") or []):
        for c_idx, card in enumerate(rule.get("cards") or []):
            if not isinstance(card, dict):
                continue
            ctype = str(card.get("type") or "")
            raw_str = json.dumps(card, ensure_ascii=False)
            if "请替换" in raw_str:
                errors.append(f"rules[{idx}].cards[{c_idx}]({ctype}) 仍包含示例占位符文本「请替换...」")
            if ctype == "product":
                for field_name in ("product_id", "author_id"):
                    val = card.get(field_name)
                    if not isinstance(val, str) or not val.isdigit() or int(val) <= 0:
                        errors.append(
                            f"rules[{idx}].cards[{c_idx}](product).{field_name} 必须为正整数十进制字符串，当前为 {val!r}"
                        )
            elif ctype in ("aweme_video", "video"):
                src = card.get("src")
                if not isinstance(src, str) or not src.isdigit() or int(src) <= 0:
                    errors.append(
                        f"rules[{idx}].cards[{c_idx}]({ctype}).src 必须为正整数作品 ID 字符串，当前为 {src!r}"
                    )

    if errors and not allow_placeholder:
        raise DouyinCliError(
            message=(
                "商业卡片配置预检未通过（如仅做协议连通性测试可追加 --allow-placeholder，正式上线前必须替换为真实值）：\n- "
                + "\n- ".join(errors)
            ),
            code="INVALID_BIZ_CARD_CONFIG",
        )
    return errors


def _wait_for_healthz(url: str, timeout_sec: float = 10.0) -> None:
    """轮询本地 /healthz 直到服务就绪，避免 Windows 杀软首次扫描冷启动超时导致误报"""
    deadline = time.monotonic() + timeout_sec
    last_err = ""
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            last_err = str(exc)
        time.sleep(0.2)
    raise DouyinCliError(
        message=f"本地分身服务在 {timeout_sec}s 内未通过 /healthz 就绪检查: {last_err}",
        code="SERVER_START_TIMEOUT",
    )


def cmd_verify_and_pack(project_dir: Path, out_zip: Path, allow_placeholder: bool = False) -> dict[str, Any]:
    """预检卡片配置 -> 轮询 /healthz 启动本地服务 -> 跑官方 check-runtime.mjs 验收 -> 按白名单打包合规 ZIP"""
    node_bin = shutil.which("node")
    if not node_bin:
        raise DouyinCliError(message="本机未找到 node（需要 Node.js 18+），无法运行本地验收", code="NODE_NOT_FOUND")
    if not (project_dir / "server.js").is_file() or not (project_dir / "check-runtime.mjs").is_file():
        raise DouyinCliError(message=f"目录缺少 server.js 或 check-runtime.mjs: {project_dir}", code="INVALID_PROJECT_DIR")

    card_warnings = _validate_biz_cards(project_dir, allow_placeholder=allow_placeholder)

    server_proc = subprocess.Popen(
        [node_bin, "server.js"],
        cwd=str(project_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    try:
        _wait_for_healthz("http://127.0.0.1:8000/healthz", timeout_sec=10.0)
        check_proc = subprocess.run(
            [node_bin, "check-runtime.mjs", "http://127.0.0.1:8000"],
            cwd=str(project_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
        )
        if check_proc.returncode != 0:
            raise DouyinCliError(
                message=f"本地 check-runtime.mjs 验收失败:\n{check_proc.stdout}\n{check_proc.stderr}",
                code="RUNTIME_CHECK_FAILED",
            )
    finally:
        server_proc.terminate()
        try:
            server_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server_proc.kill()

    # 验收通过，按白名单打 ZIP（确保根目录平铺且不含 node_modules / 敏感凭据）
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    packed_files: list[str] = []
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_name in sorted(PACK_WHITELIST_FILES):
            fp = project_dir / file_name
            if fp.is_file():
                zf.write(fp, arcname=file_name)
                packed_files.append(file_name)

    zip_size = out_zip.stat().st_size
    if zip_size > MAX_ZIP_BYTES:
        out_zip.unlink(missing_ok=True)
        raise DouyinCliError(message=f"ZIP 体积 {zip_size} 字节超过官方 20MiB 上限", code="ZIP_TOO_LARGE")

    return {
        "ok": True,
        "runtime_check_passed": True,
        "card_config_ready_for_prod": len(card_warnings) == 0,
        "card_warnings": card_warnings,
        "zip_path": str(out_zip.resolve()),
        "zip_size_kb": round(zip_size / 1024, 2),
        "packed_files": packed_files,
        "next_steps_after_user_confirm": [
            f"1. 上传代码包: douyin-open-cli high-code-avatar code upload --file \"{out_zip.resolve()}\" --yes",
            "2. 发起发布:   douyin-open-cli high-code-avatar publish start --code-artifact-url <上一步返回的URL> --yes",
            "3. 轮询状态:   douyin-open-cli high-code-avatar publish status（等待 Publish.Status == DEPLOYED，约 3~5 分钟）",
            "4. 开通/切流:  douyin-open-cli avatar biz activate --biz-id format --is-douyin-cli-external-biz-id=true --yes",
        ],
    }


def cmd_voice_prep(input_media: Path | None, output_mp3: Path | None) -> dict[str, Any]:
    """拉取官方音色克隆台词；如传入视频/音频，用 ffmpeg 提取并转码为 ≤8MiB 的清晰 mp3"""
    cfg_resp = run_cli(["avatar", "voice", "config"], timeout=20)
    out: dict[str, Any] = {
        "voice_config": cfg_resp.payload,
        "audio_prepared": False,
    }

    if input_media and output_mp3:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise DouyinCliError(message="未检测到 ffmpeg，无法自动提取/转码人声音频", code="FFMPEG_NOT_FOUND")
        if not input_media.is_file():
            raise DouyinCliError(message=f"输入媒体文件不存在: {input_media}", code="FILE_NOT_FOUND")

        output_mp3.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                str(input_media),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "24000",
                "-b:a",
                "96k",
                str(output_mp3),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        if proc.returncode != 0:
            raise DouyinCliError(message=f"音频提取失败: {proc.stderr[-300:]}", code="FFMPEG_FAILED")

        size_bytes = output_mp3.stat().st_size
        if size_bytes > MAX_VOICE_BYTES:
            raise DouyinCliError(
                message=f"输出音频 {round(size_bytes / 1024 / 1024, 2)}MB 超过官方 8MiB 上限，请裁短至 1~2 分钟以内",
                code="VOICE_TOO_LARGE",
            )
        out["audio_prepared"] = True
        out["output_mp3"] = str(output_mp3.resolve())
        out["size_kb"] = round(size_bytes / 1024, 2)
        out["next_command_after_user_confirm"] = (
            f"douyin-open-cli avatar voice create --audio-data \"@{output_mp3.resolve()}\" --audio-format mp3 --yes"
        )

    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="抖音私域变现分身工坊与音色克隆辅助")
    sub = parser.add_subparsers(dest="action", required=True)

    sub.add_parser("status", help="只读查询账号分身、场景、部署与音色全貌")

    p_pull = sub.add_parser("pull-template", help="拉取并解压官方 Node.js 18 自建分身模板")
    p_pull.add_argument("--out-dir", type=Path, required=True, help="模板解压目录")

    p_gen = sub.add_parser("generate-biz-agent", help="按商业配置 JSON 生成带变现卡片的 agent.js")
    p_gen.add_argument("--project-dir", type=Path, required=True, help="已解压的官方模板目录")
    p_gen.add_argument("--config", type=Path, required=True, help="商业规则与卡片配置 JSON 文件")

    p_pack = sub.add_parser("verify-and-pack", help="卡片预检 + 本地验收 check-runtime.mjs 并打合规 ZIP")
    p_pack.add_argument("--project-dir", type=Path, required=True, help="分身项目目录")
    p_pack.add_argument("--out-zip", type=Path, required=True, help="输出 ZIP 路径")
    p_pack.add_argument(
        "--allow-placeholder",
        action="store_true",
        help="仅协议测试时允许保留示例占位符（正式上线严禁开启）",
    )

    p_vp = sub.add_parser("voice-prep", help="拉取官方录音台词，可选用 ffmpeg 提取转码人声 mp3")
    p_vp.add_argument("--input", type=Path, default=None, help="可选：待提取人声的视频/音频路径")
    p_vp.add_argument("--output", type=Path, default=None, help="可选：输出 mp3 路径")

    args = parser.parse_args()
    try:
        if args.action == "status":
            out = cmd_status()
        elif args.action == "pull-template":
            out = cmd_pull_template(args.out_dir)
        elif args.action == "generate-biz-agent":
            out = cmd_generate_biz_agent(args.project_dir, args.config)
        elif args.action == "verify-and-pack":
            out = cmd_verify_and_pack(args.project_dir, args.out_zip, allow_placeholder=args.allow_placeholder)
        elif args.action == "voice-prep":
            out = cmd_voice_prep(args.input, args.output)
        else:
            raise ValueError(f"未知动作: {args.action}")
        print(json.dumps(out, ensure_ascii=False, indent=2))
    except DouyinCliError as err:
        print(json.dumps({"ok": False, "error": str(err), "code": err.code}, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
