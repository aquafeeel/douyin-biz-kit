"""
闭环二：商业全形态发布流水线（biz_publish.py）

核心原则（防翻车安全闸）：
- 默认只做方案组装、体积风险评估与本地预演，绝不自动调用 video publish！
- 只有用户显式确认素材后，加 --confirm-upload 才执行 video upload / upload-image，
  并生成最终 publish.json 与人工确认清单，停在投稿前最后一步。

子命令：
1. compress       : 调用本机 ffmpeg 将大视频智能压制到目标体积（默认 15MB），规避 CLI 120 秒写死超时。
2. prepare-video  : 组装商业视频投稿方案（支持小程序推广挂载、POI 门店推广、防搬运禁下载、BGM 卡点、封面）。
3. prepare-slides : 组装图文 Slides 投稿方案（publish_way=1 + publish_clip）。
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from cli_adapter import DouyinCliError, get_cli_version, has_cli_command, run_cli

logger = logging.getLogger("biz_publish")

# 经验阈值：保守按 250KB/s 上行估算，单文件超过 22MB 即提示高超时风险
SAFE_UPLOAD_MB = 22.0


def _probe_duration_seconds(media_path: Path) -> float | None:
    """使用 ffprobe 获取视频时长（秒）；无 ffprobe 时返回 None"""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    try:
        proc = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(media_path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return float(proc.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def cmd_compress(input_path: Path, output_path: Path, target_mb: float) -> dict[str, Any]:
    """根据目标体积自动计算视频码率，用 ffmpeg 压制成 H.264/AAC MP4 规避 120s 上传超时"""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise DouyinCliError(
            message="本机未检测到 ffmpeg，无法自动压制视频。请先安装 ffmpeg 或手动压缩视频至 20MB 以内。",
            code="FFMPEG_NOT_FOUND",
        )
    if not input_path.is_file():
        raise DouyinCliError(message=f"输入视频不存在: {input_path}", code="FILE_NOT_FOUND")

    orig_mb = round(input_path.stat().st_size / (1024 * 1024), 2)
    duration = _probe_duration_seconds(input_path) or 60.0
    # 预留 128kbps 给音频，其余按目标体积 90% 安全余量分配给视频码率
    total_kbps = (target_mb * 0.9 * 8192) / max(duration, 1.0)
    video_kbps = max(int(total_kbps - 128), 350)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(input_path),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-b:v",
        f"{video_kbps}k",
        "-maxrate",
        f"{int(video_kbps * 1.2)}k",
        "-bufsize",
        f"{video_kbps * 2}k",
        "-vf",
        "scale='min(1080,iw)':-2",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if proc.returncode != 0:
        raise DouyinCliError(message=f"ffmpeg 压制失败: {proc.stderr[-300:]}", code="FFMPEG_FAILED")

    new_mb = round(output_path.stat().st_size / (1024 * 1024), 2)
    return {
        "ok": True,
        "input_file": str(input_path),
        "output_file": str(output_path),
        "duration_sec": round(duration, 1),
        "original_mb": orig_mb,
        "compressed_mb": new_mb,
        "target_video_kbps": video_kbps,
    }


def _build_commercial_fields(args: argparse.Namespace) -> dict[str, Any]:
    """组装商业变现与控制字段（小程序、POI 门店、防搬运、BGM、可见范围）"""
    payload: dict[str, Any] = {
        "text": args.title,
        "private_status": args.private,
        "download_type": 1 if args.no_download else 0,
    }
    if args.micro_app_id:
        payload["micro_app_id"] = args.micro_app_id
        if args.micro_app_title:
            payload["micro_app_title"] = args.micro_app_title
        if args.micro_app_url:
            payload["micro_app_url"] = args.micro_app_url
    if args.task_id:
        payload["task_id"] = int(args.task_id)
    if args.poi_id:
        payload["poi_id"] = args.poi_id
        if args.poi_commerce:
            payload["poi_commerce"] = True
    if args.music_id:
        payload["music_id"] = int(args.music_id)
        if args.music_begin_ms is not None:
            payload["music_begin_time"] = args.music_begin_ms
        if args.music_end_ms is not None:
            payload["music_end_time"] = args.music_end_ms
        if args.music_volume is not None:
            payload["music_volume"] = args.music_volume
    return payload


def cmd_prepare_video(args: argparse.Namespace) -> dict[str, Any]:
    """准备普通商业视频投稿方案，默认不上传不发布；传入 --confirm-upload 时上传素材并生成 publish.json"""
    video_path = Path(args.video).resolve()
    if not video_path.is_file():
        raise DouyinCliError(message=f"视频文件不存在: {video_path}", code="FILE_NOT_FOUND")

    size_mb = round(video_path.stat().st_size / (1024 * 1024), 2)
    duration = _probe_duration_seconds(video_path)
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    payload = _build_commercial_fields(args)
    payload["publish_way"] = 0
    if args.cover_tsp is not None:
        payload["cover_tsp"] = args.cover_tsp

    warnings: list[str] = []
    if size_mb > SAFE_UPLOAD_MB:
        warnings.append(
            f"视频体积 {size_mb}MB 偏大，CLI 上传超时写死 120 秒，建议先执行 compress 压到 15MB 以内再上传。"
        )
    if len(args.title) > 1000:
        raise DouyinCliError(message="标题总字数不能超过 1000 字", code="TITLE_TOO_LONG")

    cover_path: Path | None = Path(args.cover).resolve() if args.cover else None
    if cover_path and not cover_path.is_file():
        raise DouyinCliError(message=f"封面文件不存在: {cover_path}", code="COVER_NOT_FOUND")

    uploaded_video_id = ""
    uploaded_image_id = ""

    if args.confirm_upload:
        if not has_cli_command(["video", "upload"]) or not has_cli_command(["video", "publish"]):
            raise DouyinCliError(
                message=(
                    f"当前本机抖音开放 CLI（v{get_cli_version()}）已由官方移除 video upload / video publish 命令，"
                    "无法通过命令行上传投稿；你仍可使用 compress 压制视频后前往抖音创作者中心网页发布。"
                ),
                code="CLI_PUBLISH_REMOVED",
            )
        logger.info("已获上传确认，开始上传视频: %s (%.2f MB)", video_path.name, size_mb)
        v_resp = run_cli(["video", "upload", "--file", str(video_path), "--yes"], is_write=True, timeout=135)
        v_obj = v_resp.payload.get("video") or v_resp.payload
        uploaded_video_id = str(v_obj.get("video_id") or "")
        if not uploaded_video_id:
            raise DouyinCliError(message="视频上传返回中缺少 video_id，请检查原始响应", code="MISSING_VIDEO_ID")
        payload["video_id"] = uploaded_video_id

        if cover_path:
            logger.info("开始上传自定义封面: %s", cover_path.name)
            img_resp = run_cli(
                ["video", "upload-image", "--file", str(cover_path), "--yes"], is_write=True, timeout=60
            )
            img_obj = img_resp.payload.get("image") or img_resp.payload
            uploaded_image_id = str(img_obj.get("image_id") or "")
            if not uploaded_image_id:
                raise DouyinCliError(message="封面上传返回中缺少 image_id", code="MISSING_IMAGE_ID")
            payload["custom_cover_image_url"] = uploaded_image_id
    else:
        payload["video_id"] = "<PENDING_UPLOAD_VIDEO_ID>"
        if cover_path:
            payload["custom_cover_image_url"] = "<PENDING_UPLOAD_IMAGE_ID>"

    publish_json_path = out_dir / "publish.json"
    publish_json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "stage": "uploaded_ready_for_publish_confirmation" if args.confirm_upload else "plan_only_not_uploaded",
        "video_file": str(video_path),
        "video_size_mb": size_mb,
        "duration_sec": round(duration, 1) if duration is not None else None,
        "cover_file": str(cover_path) if cover_path else None,
        "uploaded_video_id": uploaded_video_id or None,
        "uploaded_image_id": uploaded_image_id or None,
        "warnings": warnings,
        "publish_json_path": str(publish_json_path),
        "publish_payload": payload,
        "next_command_after_user_confirm": (
            f"douyin-open-cli video publish --data \"@{publish_json_path}\" --yes"
            if args.confirm_upload
            else "请先让用户确认方案；确认上传后再追加 --confirm-upload，最后经用户确认再执行 video publish。"
        ),
    }


def cmd_prepare_slides(args: argparse.Namespace) -> dict[str, Any]:
    """准备图文 Slides 投稿方案（publish_way=1 + publish_clip）"""
    image_paths = [Path(p).resolve() for p in args.images]
    if len(image_paths) < 2:
        raise DouyinCliError(message="图文 Slides 投稿至少需要 2 张图片", code="TOO_FEW_IMAGES")
    for p in image_paths:
        if not p.is_file():
            raise DouyinCliError(message=f"图片不存在: {p}", code="FILE_NOT_FOUND")

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.confirm_upload and (not has_cli_command(["video", "upload-image"]) or not has_cli_command(["video", "publish"])):
        raise DouyinCliError(
            message=(
                f"当前本机抖音开放 CLI（v{get_cli_version()}）已由官方移除 video upload-image / video publish 命令，"
                "无法通过命令行上传图文投稿；请前往抖音创作者中心网页发布。"
            ),
            code="CLI_PUBLISH_REMOVED",
        )

    clips: list[dict[str, Any]] = []
    for idx, img_path in enumerate(image_paths):
        if args.confirm_upload:
            img_resp = run_cli(
                ["video", "upload-image", "--file", str(img_path), "--yes"], is_write=True, timeout=60
            )
            img_obj = img_resp.payload.get("image") or img_resp.payload
            image_id = str(img_obj.get("image_id") or "")
            width = int(img_obj.get("width") or 1080)
            height = int(img_obj.get("height") or 1440)
            if not image_id:
                raise DouyinCliError(message=f"图片 {img_path.name} 上传未返回 image_id", code="MISSING_IMAGE_ID")
        else:
            image_id = f"<PENDING_IMAGE_ID_{idx + 1}>"
            width, height = 1080, 1440

        clips.append(
            {
                "slides_clip_type": 2,  # 2 = SlidesImageClip
                "image_id": image_id,
                "width": width,
                "height": height,
                "is_cover": idx == 0,
            }
        )

    payload = _build_commercial_fields(args)
    payload["publish_way"] = 1
    payload["publish_clip"] = {
        "clips": clips,
        "slides_duration": {
            "auto_slide_duration": 2.0,
            "total_duration": float(len(clips) * 2),
        },
    }

    publish_json_path = out_dir / "publish_slides.json"
    publish_json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "stage": "uploaded_ready_for_publish_confirmation" if args.confirm_upload else "plan_only_not_uploaded",
        "image_count": len(image_paths),
        "publish_json_path": str(publish_json_path),
        "publish_payload": payload,
        "note": "图文 Slides 投稿依赖账号的 publish_clip 服务端准入；建议首次使用 --private 1（仅自己可见）验证效果。",
        "next_command_after_user_confirm": (
            f"douyin-open-cli video publish --data \"@{publish_json_path}\" --yes"
            if args.confirm_upload
            else "请用户确认图片顺序与文案后追加 --confirm-upload 上传图片。"
        ),
    }


def _add_common_commercial_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--title", required=True, help="完整标题文案（可含 #话题，总长 ≤ 1000）")
    p.add_argument("--out-dir", default="./publish_out", help="publish.json 输出目录")
    p.add_argument("--private", type=int, choices=[0, 1, 2], default=0, help="可见范围：0全部 1仅自己 2好友")
    p.add_argument("--no-download", action="store_true", help="禁止他人下载（防搬运）")
    p.add_argument("--micro-app-id", default="", help="挂载小程序 ID")
    p.add_argument("--micro-app-title", default="", help="小程序锚点标题")
    p.add_argument("--micro-app-url", default="", help="小程序落地页 path")
    p.add_argument("--task-id", default="", help="小程序推广计划任务 ID")
    p.add_argument("--poi-id", default="", help="本地生活门店 POI ID")
    p.add_argument("--poi-commerce", action="store_true", help="开启 POI 门店推广能力")
    p.add_argument("--music-id", default="", help="指定抖音音乐 ID")
    p.add_argument("--music-begin-ms", type=int, default=None, help="音乐开始时间（毫秒）")
    p.add_argument("--music-end-ms", type=int, default=None, help="音乐结束时间（毫秒）")
    p.add_argument("--music-volume", type=int, default=None, help="音乐音量")
    p.add_argument("--confirm-upload", action="store_true", help="确认执行远端素材上传（仍不投稿）")


def main() -> None:
    parser = argparse.ArgumentParser(description="抖音商业全形态发布流水线（默认停在投稿前）")
    sub = parser.add_subparsers(dest="action", required=True)

    p_cmp = sub.add_parser("compress", help="用 ffmpeg 智能压缩大视频，避免 120s 上传超时")
    p_cmp.add_argument("input", type=Path, help="原视频路径")
    p_cmp.add_argument("output", type=Path, help="压制后输出路径")
    p_cmp.add_argument("--target-mb", type=float, default=15.0, help="目标体积 MB（默认 15）")

    p_vid = sub.add_parser("prepare-video", help="准备普通商业视频投稿方案")
    p_vid.add_argument("video", help="本地视频路径")
    p_vid.add_argument("--cover", default="", help="自定义封面图片路径")
    p_vid.add_argument("--cover-tsp", type=float, default=None, help="封面抽帧时间点（秒）")
    _add_common_commercial_args(p_vid)

    p_sld = sub.add_parser("prepare-slides", help="准备图文 Slides 投稿方案")
    p_sld.add_argument("images", nargs="+", help="按顺序排列的多张图片路径")
    _add_common_commercial_args(p_sld)

    args = parser.parse_args()
    try:
        if args.action == "compress":
            out = cmd_compress(args.input, args.output, args.target_mb)
        elif args.action == "prepare-video":
            out = cmd_prepare_video(args)
        elif args.action == "prepare-slides":
            out = cmd_prepare_slides(args)
        else:
            raise ValueError(f"未知动作: {args.action}")
        print(json.dumps(out, ensure_ascii=False, indent=2))
    except DouyinCliError as err:
        print(json.dumps({"ok": False, "error": str(err), "code": err.code}, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
