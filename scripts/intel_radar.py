"""
闭环一：选品与竞品情报雷达（intel_radar.py）

子命令：
1. breakdown  : 丢链接/分享口令/作品 ID，拉元数据 + 文稿 + 一级热评 + 楼中楼，计算互动结构三比值。
2. track      : 跨体裁赛道情报（普通视频 + 图文自动 batch video get 补齐 + 可选时长分层对比）。
3. competitor : 对标账号分析（基于 OpenUserId 多数票机制过滤同名杂鱼账号）。
"""

from __future__ import annotations

import argparse
import json
import logging
import statistics
import sys
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from cli_adapter import (
    DouyinCliError,
    batch_video_get,
    extract_video_id,
    get_cli_version,
    has_cli_command,
    run_cli,
    strip_screenshot_urls,
)

logger = logging.getLogger("intel_radar")


def _safe_int(val: Any) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


def _calc_engagement_ratios(digg: int, comment: int, collect: int, share: int) -> dict[str, float]:
    """计算商业内容核心三比值：收藏/赞（存）、评论/赞（吵/问）、分享/赞（转）"""
    base = max(digg, 1)
    return {
        "collect_to_digg_pct": round(collect / base * 100, 2),
        "comment_to_digg_pct": round(comment / base * 100, 2),
        "share_to_digg_pct": round(share / base * 100, 2),
    }


def _extract_item_stats(video_obj: dict[str, Any]) -> dict[str, Any]:
    """从 video get 单条记录中提取标准化字段与互动计数（兼容 ItemInfo.BaseInfo / StatisticsInfo）"""
    info = video_obj.get("ItemInfo") or video_obj
    base_info = info.get("BaseInfo") or info
    st = info.get("StatisticsInfo") or info.get("Statistics") or info.get("StatisticInfo") or info.get("statistics") or {}
    digg = _safe_int(st.get("DiggCountI64") or st.get("DiggCount") or st.get("digg_count"))
    comment = _safe_int(st.get("CommentCountI64") or st.get("CommentCount") or st.get("comment_count"))
    collect = _safe_int(st.get("CollectCountI64") or st.get("CollectCount") or st.get("collect_count"))
    share = _safe_int(st.get("ShareCountI64") or st.get("ShareCount") or st.get("share_count"))

    # 提取作者信息与 OpenUserId
    author_name = ""
    open_user_id = str(base_info.get("OpenUserId") or "")
    related_users = video_obj.get("RelatedUserInfo") or {}
    if isinstance(related_users, dict) and related_users:
        first_user = next(iter(related_users.values()))
        if isinstance(first_user, dict):
            base = first_user.get("BaseInfo") or first_user
            author_name = str(base.get("Nickname") or "")
            open_user_id = open_user_id or str(base.get("OpenUserId") or base.get("OpenId") or "")

    video_meta = info.get("VideoInfo") or {}
    return {
        "title": str(
            base_info.get("Desc")
            or base_info.get("ItemTitle")
            or base_info.get("Caption")
            or info.get("Desc")
            or info.get("title")
            or ""
        ),
        "create_time": _safe_int(base_info.get("CreateTime") or info.get("CreateTime") or info.get("create_time")),
        "duration_ms": _safe_int(video_meta.get("Duration") or info.get("Duration") or info.get("duration")),
        "author_nickname": author_name,
        "author_open_user_id": open_user_id,
        "stats": {
            "digg": digg,
            "comment": comment,
            "collect": collect,
            "share": share,
        },
        "ratios": _calc_engagement_ratios(digg, comment, collect, share),
    }


def cmd_breakdown(raw_input: str, max_comments: int, fetch_replies_top: int) -> dict[str, Any]:
    """
    拆解单条作品：元数据 + 完整文稿（缺文稿优雅降级）+ 高赞评论及楼中楼。
    NOTE: 挂车带货/商业广告视频在 video get 中常返回 NotExistVideos，此时优雅降级不中断，
          继续试探 video text 并完整拉取一级评论与楼中楼，保证选品痛点挖掘不中断。
    """
    vid = extract_video_id(raw_input)
    detail_map = batch_video_get([vid])
    if vid in detail_map:
        meta_status = "ok"
        meta = _extract_item_stats(detail_map[vid])
    else:
        meta_status = "unavailable_likely_commercial_ad"
        logger.warning("作品 %s 在 video get 中不可见（常见于挂车/商业广告视频），自动降级拉取文稿与评论", vid)
        meta = {
            "title": "",
            "create_time": 0,
            "duration_ms": 0,
            "author_nickname": "",
            "author_open_user_id": "",
            "stats": {"digg": 0, "comment": 0, "collect": 0, "share": 0},
            "ratios": {"collect_to_digg_pct": 0.0, "comment_to_digg_pct": 0.0, "share_to_digg_pct": 0.0},
        }

    # 获取文稿（约八成公开视频有，缺文稿时不中断整个流程）
    transcript_status = "ok"
    raw_text = ""
    try:
        txt_resp = run_cli(["video", "text", "--video-id", vid], timeout=30)
        raw_text = str(txt_resp.payload.get("high_quality_text") or "")
        if not raw_text.strip():
            transcript_status = "empty"
    except DouyinCliError as err:
        transcript_status = f"missing ({err.code})"
        logger.warning("作品 %s 无可用文稿: %s", vid, err.code)

    clean_text = strip_screenshot_urls(raw_text)

    # 拉取一级评论
    comments: list[dict[str, Any]] = []
    cursor = "0"
    while len(comments) < max_comments:
        page_size = min(50, max_comments - len(comments))
        try:
            c_resp = run_cli(
                ["comment", "list", "--video-id", vid, "--page-size", str(page_size), "--page-token", cursor],
                timeout=30,
            )
        except DouyinCliError as err:
            logger.warning("拉取评论中断: %s", err)
            break

        batch = c_resp.payload.get("comments") or []
        if not isinstance(batch, list) or not batch:
            break

        for c in batch:
            comments.append(
                {
                    "cid": str(c.get("cid") or ""),
                    "text": str(c.get("text") or ""),
                    "digg": _safe_int(c.get("digg_count")),
                    "reply_total": _safe_int(c.get("reply_comment_total")),
                    "create_time": _safe_int(c.get("create_time")),
                    "replies": [],
                }
            )
        has_more = bool(c_resp.payload.get("has_more"))
        next_cursor = str(c_resp.payload.get("cursor") or "")
        if not has_more or not next_cursor or next_cursor == cursor:
            break
        cursor = next_cursor

    comments.sort(key=lambda x: x["digg"], reverse=True)

    # 对按赞排名前 fetch_replies_top 条热评主动拉取楼中楼
    # NOTE: v1.0.6 comment list 不返回 reply_comment_total，不能依赖该字段过滤
    replied_fetched = 0
    for c in comments[:fetch_replies_top]:
        if not c["cid"]:
            continue
        try:
            r_resp = run_cli(
                [
                    "comment",
                    "reply-list",
                    "--video-id",
                    vid,
                    "--comment-id",
                    c["cid"],
                    "--page-size",
                    "10",
                    "--page-token",
                    "0",
                ],
                timeout=20,
            )
            r_list = r_resp.payload.get("comments") or []
            c["replies"] = [
                {
                    "text": str(r.get("text") or ""),
                    "digg": _safe_int(r.get("digg_count")),
                }
                for r in r_list[:8]
            ]
            if c["replies"]:
                replied_fetched += 1
        except DouyinCliError:
            continue

    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "video_id": vid,
        "meta_status": meta_status,
        **meta,
        "transcript_status": transcript_status,
        "transcript_clean_chars": len(clean_text),
        "transcript": clean_text,
        "comments_sampled": len(comments),
        "top_comments": comments[:35],
    }


def cmd_track(
    keywords: list[str],
    days: int,
    pages: int,
    include_image_text: bool,
    compare_durations: bool,
) -> dict[str, Any]:
    """跨体裁赛道情报雷达：视频搜索 + 图文搜索（自动批量补全互动数据）+ 本地时长分层对比"""
    if not has_cli_command(["search", "video"]):
        raise DouyinCliError(
            message=(
                f"当前本机抖音开放 CLI（v{get_cli_version()}）已由官方移除 search 搜索命令，"
                "无法执行关键词赛道扫描；请改用「丢链接拆爆款（breakdown）」拆解指定同行视频与评论区。"
            ),
            code="CLI_SEARCH_REMOVED",
        )
    video_items: dict[str, dict[str, Any]] = {}
    image_text_items: dict[str, dict[str, Any]] = {}
    duration_summary: dict[str, dict[str, Any]] = {}

    # 开启时长 ROI 对比时，至少翻 3 页保证本地分桶样本量充足
    effective_pages = max(pages, 3) if compare_durations else pages

    for kw in keywords:
        # 1. V3 视频搜索（按赞排序）
        cursor = 0
        search_id = ""
        for _ in range(effective_pages):
            args = [
                "search",
                "video",
                "--keyword",
                kw,
                "--count",
                "10",
                "--sort-type",
                "1",
                "--publish-time",
                str(days),
            ]
            if search_id:
                args.extend(["--search-id", search_id, "--cursor", str(cursor)])
            try:
                resp = run_cli(args, timeout=40)
            except DouyinCliError as err:
                logger.warning("视频搜索 '%s' 失败: %s", kw, err)
                break

            vlist = resp.payload.get("video_list") or []
            for v in vlist:
                vid = str(v.get("item_id") or "")
                if not vid or vid in video_items:
                    continue
                st = v.get("statistics") or {}
                hqt = strip_screenshot_urls(str(v.get("high_quality_text") or ""))
                dur_ms = _safe_int(v.get("duration"))
                video_items[vid] = {
                    "item_id": vid,
                    "keyword": kw,
                    "format": "video",
                    "title": str(v.get("title") or ""),
                    "nickname": str(v.get("nickname") or ""),
                    "duration_ms": dur_ms,
                    "duration_s": round(dur_ms / 1000, 1),
                    "create_time": _safe_int(v.get("create_time")),
                    "digg": _safe_int(st.get("digg_count")),
                    "comment": _safe_int(st.get("comment_count")),
                    "collect": _safe_int(st.get("collect_count")),
                    "share": _safe_int(st.get("share_count")),
                    "has_transcript": bool(hqt),
                    "transcript_excerpt": hqt[:1200],
                    "link": str(v.get("link") or ""),
                }
            if not resp.payload.get("has_more"):
                break
            cursor = _safe_int(resp.payload.get("cursor"))
            search_id = str(resp.payload.get("search_id") or search_id)

    # 1.5 统一用 batch_video_get 补齐所有搜索视频的真实 comment/collect/share 与三比值
    # NOTE: search video 实测只返回 digg_count，其余互动项为 0，必须经 video get 补齐才能与图文公平对比
    if video_items:
        enriched_videos = batch_video_get(list(video_items.keys()))
        for vid, v_obj in video_items.items():
            if vid in enriched_videos:
                meta = _extract_item_stats(enriched_videos[vid])
                v_obj["digg"] = meta["stats"]["digg"] or v_obj["digg"]
                v_obj["comment"] = meta["stats"]["comment"]
                v_obj["collect"] = meta["stats"]["collect"]
                v_obj["share"] = meta["stats"]["share"]
                v_obj["ratios"] = meta["ratios"]
            else:
                v_obj["ratios"] = _calc_engagement_ratios(
                    v_obj["digg"], v_obj["comment"], v_obj["collect"], v_obj["share"]
                )

    for kw in keywords:
        # 2. V3 图文搜索（自动 batch video get 补齐点赞/收藏/评论）
        if include_image_text:
            try:
                it_resp = run_cli(
                    ["search", "image-text", "--keyword", kw, "--count", "10", "--sort-type", "1"],
                    timeout=35,
                )
                raw_it = it_resp.payload.get("data") or []
                new_ids: list[str] = []
                for item in raw_it:
                    iid = str(item.get("item_id") or "")
                    if iid and iid not in image_text_items:
                        image_text_items[iid] = {
                            "item_id": iid,
                            "keyword": kw,
                            "format": "image_text",
                            "title": str(item.get("title") or ""),
                            "nickname": str(item.get("nickname") or ""),
                            "share_url": str(item.get("share_url") or ""),
                        }
                        new_ids.append(iid)
                if new_ids:
                    enriched = batch_video_get(new_ids)
                    for iid in new_ids:
                        if iid in enriched:
                            meta = _extract_item_stats(enriched[iid])
                            image_text_items[iid].update(
                                {
                                    "create_time": meta["create_time"],
                                    "digg": meta["stats"]["digg"],
                                    "comment": meta["stats"]["comment"],
                                    "collect": meta["stats"]["collect"],
                                    "share": meta["stats"]["share"],
                                    "ratios": meta["ratios"],
                                }
                            )
            except DouyinCliError as err:
                logger.warning("图文搜索 '%s' 失败: %s", kw, err)

    # 3. 基于真实 duration_s 本地精确分桶对比 ROI（彻底规避 search all --duration 服务端假过滤坑）
    buckets: dict[str, list[dict[str, Any]]] = {
        "under_1min": [],
        "1_to_5min": [],
        "over_5min": [],
    }
    for v in video_items.values():
        dur = float(v.get("duration_s") or 0.0)
        if dur <= 0:
            continue
        if dur < 60.0:
            buckets["under_1min"].append(v)
        elif dur < 300.0:
            buckets["1_to_5min"].append(v)
        else:
            buckets["over_5min"].append(v)

    for bucket_label, items in buckets.items():
        diggs = [int(x["digg"]) for x in items]
        collect_pcts = [float((x.get("ratios") or {}).get("collect_to_digg_pct", 0.0)) for x in items]
        share_pcts = [float((x.get("ratios") or {}).get("share_to_digg_pct", 0.0)) for x in items]
        over_1k = sum(1 for d in diggs if d >= 1000)
        duration_summary[bucket_label] = {
            "sample_count": len(items),
            "median_digg": int(statistics.median(diggs)) if diggs else 0,
            "mean_digg": int(round(statistics.mean(diggs))) if diggs else 0,
            "max_digg": max(diggs) if diggs else 0,
            "over_1k_count": over_1k,
            "over_1k_rate_pct": round(over_1k / len(items) * 100, 1) if items else 0.0,
            "median_collect_to_digg_pct": round(statistics.median(collect_pcts), 2) if collect_pcts else 0.0,
            "median_share_to_digg_pct": round(statistics.median(share_pcts), 2) if share_pcts else 0.0,
        }

    sorted_videos = sorted(video_items.values(), key=lambda x: x["digg"], reverse=True)
    sorted_it = sorted(image_text_items.values(), key=lambda x: _safe_int(x.get("digg")), reverse=True)
    transcript_cov = (
        round(sum(1 for v in sorted_videos if v["has_transcript"]) / len(sorted_videos) * 100, 1)
        if sorted_videos
        else 0.0
    )

    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "keywords": keywords,
        "days": days,
        "video_count": len(sorted_videos),
        "video_transcript_coverage_pct": transcript_cov,
        "image_text_count": len(sorted_it),
        "duration_roi_comparison": duration_summary,
        "top_videos": sorted_videos[:40],
        "top_image_texts": sorted_it[:20],
    }


def cmd_competitor(nickname: str, pages: int) -> dict[str, Any]:
    """
    对标账号纯 CLI 分析：
    1. search users 拉候选账号资料（若撞同名列出全部候选）。
    2. search video 按昵称翻页拉高赞作品，过滤昵称精确匹配项。
    3. 批量 video get 提取 OpenUserId，通过多数票过滤同名杂鱼账号并补齐四项互动比值。
    """
    if not has_cli_command(["search", "users"]) or not has_cli_command(["search", "video"]):
        raise DouyinCliError(
            message=(
                f"当前本机抖音开放 CLI（v{get_cli_version()}）已由官方移除 search 搜索命令，"
                "无法按昵称自动检索对标账号；你可以直接把同行代表作链接发给我，走 breakdown 逐条深拆。"
            ),
            code="CLI_SEARCH_REMOVED",
        )
    u_resp = run_cli(["search", "users", "--keyword", nickname, "--count", "8"], timeout=30)
    users = u_resp.payload.get("result") or []
    exact_candidates = [u for u in users if str(u.get("nickname") or "").strip() == nickname.strip()]
    candidates_to_show = exact_candidates if exact_candidates else users[:5]

    matched_vids: list[str] = []
    seen_vids: set[str] = set()
    cursor = 0
    search_id = ""

    for _ in range(pages):
        args = ["search", "video", "--keyword", nickname, "--count", "10", "--sort-type", "1"]
        if search_id:
            args.extend(["--search-id", search_id, "--cursor", str(cursor)])
        try:
            v_resp = run_cli(args, timeout=35)
        except DouyinCliError:
            break
        for v in v_resp.payload.get("video_list") or []:
            if str(v.get("nickname") or "").strip() == nickname.strip():
                vid = str(v.get("item_id") or "")
                if vid and vid not in seen_vids:
                    seen_vids.add(vid)
                    matched_vids.append(vid)
        if not v_resp.payload.get("has_more"):
            break
        cursor = _safe_int(v_resp.payload.get("cursor"))
        search_id = str(v_resp.payload.get("search_id") or search_id)

    # 批量补齐详情并按 OpenUserId 多数票去重
    details = batch_video_get(matched_vids)
    parsed_items: list[dict[str, Any]] = []
    oid_counter: Counter[str] = Counter()

    for vid in matched_vids:
        if vid not in details:
            continue
        meta = _extract_item_stats(details[vid])
        meta["video_id"] = vid
        if meta["author_open_user_id"]:
            oid_counter[meta["author_open_user_id"]] += 1
        parsed_items.append(meta)

    dominant_oid = oid_counter.most_common(1)[0][0] if oid_counter else ""
    filtered_items = (
        [it for it in parsed_items if it["author_open_user_id"] == dominant_oid]
        if dominant_oid
        else parsed_items
    )
    filtered_items.sort(key=lambda x: x["stats"]["digg"], reverse=True)

    diggs = [x["stats"]["digg"] for x in filtered_items]
    warning = ""
    if len(exact_candidates) > 1:
        warning = f"存在 {len(exact_candidates)} 个同名账号「{nickname}」，已按作品 OpenUserId 多数票保留样本，请结合粉丝数确认目标账号。"

    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "query_nickname": nickname,
        "warning": warning,
        "profile_candidates": candidates_to_show,
        "sample_count": len(filtered_items),
        "sample_median_digg": int(statistics.median(diggs)) if diggs else 0,
        "note": "纯 CLI 模式获取的是搜索高赞样本，非账号全部作品。",
        "works_sample": filtered_items,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="抖音商业选品与竞品情报雷达")
    sub = parser.add_subparsers(dest="action", required=True)

    p_bd = sub.add_parser("breakdown", help="拆解单条作品（含文稿、三比值、热评与楼中楼）")
    p_bd.add_argument("target", help="分享口令、短链、网页链接或作品 ID")
    p_bd.add_argument("--comments", type=int, default=80, help="最多拉取一级评论数（默认 80）")
    p_bd.add_argument("--replies-top", type=int, default=8, help="对前 N 条有回复的热评拉取楼中楼（默认 8）")

    p_tr = sub.add_parser("track", help="跨体裁赛道情报（视频 + 图文 + 时长对比）")
    p_tr.add_argument("keywords", nargs="+", help="一个或多个行业/品类关键词")
    p_tr.add_argument("--days", type=int, choices=[1, 7, 180], default=7, help="发布时间窗口：1/7/180 天")
    p_tr.add_argument("--pages", type=int, default=2, help="每个词翻页数（默认 2）")
    p_tr.add_argument("--no-image-text", action="store_true", help="跳过图文赛道搜索")
    p_tr.add_argument("--compare-durations", action="store_true", help="开启不同视频时长 ROI 对比")

    p_cp = sub.add_parser("competitor", help="对标账号分析（OpenUserId 多数票去重）")
    p_cp.add_argument("nickname", help="目标账号准确昵称")
    p_cp.add_argument("--pages", type=int, default=4, help="搜索翻页数（默认 4）")

    args = parser.parse_args()
    try:
        if args.action == "breakdown":
            out = cmd_breakdown(args.target, args.comments, args.replies_top)
        elif args.action == "track":
            out = cmd_track(
                keywords=args.keywords,
                days=args.days,
                pages=args.pages,
                include_image_text=(not args.no_image_text),
                compare_durations=args.compare_durations,
            )
        elif args.action == "competitor":
            out = cmd_competitor(args.nickname, args.pages)
        else:
            raise ValueError(f"未知子命令: {args.action}")
        print(json.dumps(out, ensure_ascii=False, indent=2))
    except DouyinCliError as err:
        print(json.dumps({"ok": False, "error": str(err), "code": err.code}, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
