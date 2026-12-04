"""
闭环三：账号增长归因与评论区舆情哨兵（growth_audit.py）

子命令：
1. snapshot         : 拉取真实公开粉丝数（user follower-count）+ 全部作品互动数据，
                      存入每日快照，自动计算净涨粉、单作品日增量、长尾常青视频并导出 CSV。
2. comment-sentinel : 扫描自己近期作品的评论区，过滤本人已回复的评论，
                      自动识别“询价/购买意向、商务合作、负评风险、普通提问”并按优先级生成待办清单。
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import re
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cli_adapter import DouyinCliError, run_cli

logger = logging.getLogger("growth_audit")

# 商业评论意图识别规则（只用于优先级排序与分诊，不自动发送回复）
# NOTE: 避开“不行”等泛词（防止误杀“不点赞都不行”），将 P0 道德/合规风险与 AI/信任质疑单独拉高
POSITIVE_PRAISE_GUARD = re.compile(r"不点赞都不行|逗笑|笑死|太可爱|太好玩|哈哈|优秀|点赞")

INTENT_RULES: list[tuple[str, int, re.Pattern[str]]] = [
    (
        "severe_risk",
        110,
        re.compile(
            r"虐待|虐猫|虐狗|压.*尾巴|违法|违规|造假|骗子|骗人|骗钱|假货|割韭菜|智商税|维权|举报|投诉|315|退钱|退款|差评|踩雷|避雷|翻车|侵权|抄袭|起诉",
            re.IGNORECASE,
        ),
    ),
    (
        "collab_biz",
        100,
        re.compile(r"合作|商务|广告|推广|报价|代理|加盟|代运营|私信我|怎么联系", re.IGNORECASE),
    ),
    (
        "trust_or_ai_doubt",
        95,
        re.compile(r"ai生成|是ai|纯ai|用ai|假的吧|演的吧|摆拍|剧本|人唱的|配音的|不对啊|说错了|误导", re.IGNORECASE),
    ),
    (
        "pricing_inquiry",
        90,
        re.compile(r"多少钱|价格|怎么买|求链接|在哪买|怎么下单|橱窗|团购|优惠|过户|过度给我|领养|怎么报名|学费|收费", re.IGNORECASE),
    ),
    (
        "question",
        60,
        re.compile(r"[?？]|怎么整|怎么办|如何|为什么|请问|求教|教程|哪里买|能不能|可以吗"),
    ),
]


def _safe_int(val: Any) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


def _fetch_all_my_works(max_pages: int = 15) -> list[dict[str, Any]]:
    """分页拉取当前授权账号的全部可获取作品"""
    works: list[dict[str, Any]] = []
    seen: set[str] = set()
    max_time = 0

    for _ in range(max_pages):
        args = ["video", "list", "--count", "30"]
        if max_time > 0:
            args.extend(["--max-time", str(max_time)])
        resp = run_cli(args, timeout=35)
        aweme_list = resp.payload.get("AwemeList") or []
        if not isinstance(aweme_list, list) or not aweme_list:
            break

        for entry in aweme_list:
            info = entry.get("ItemInfo") or entry
            base_info = info.get("BaseInfo") or info
            vid = str(base_info.get("Id") or info.get("ItemId") or info.get("AwemeId") or info.get("item_id") or "")
            if not vid or vid in seen:
                continue
            seen.add(vid)
            st = info.get("StatisticsInfo") or info.get("Statistics") or info.get("StatisticInfo") or {}
            digg = _safe_int(st.get("DiggCountI64") or st.get("DiggCount"))
            comment = _safe_int(st.get("CommentCountI64") or st.get("CommentCount"))
            collect = _safe_int(st.get("CollectCountI64") or st.get("CollectCount"))
            share = _safe_int(st.get("ShareCountI64") or st.get("ShareCount"))
            base = max(digg, 1)
            title = str(
                base_info.get("Desc")
                or base_info.get("ItemTitle")
                or base_info.get("Caption")
                or info.get("Desc")
                or ""
            ).replace("\n", " ").strip()
            collect_pct = round(collect / base * 100, 2)
            comment_pct = round(comment / base * 100, 2)
            share_pct = round(share / base * 100, 2)
            # 粗分内容类型，方便老板在 Excel / 飞书表里一眼看清哪类内容最吃香
            if digg < 10:
                content_type_tag = "低流量样本"
            elif share_pct >= 50.0:
                content_type_tag = "社交传播型"
            elif collect_pct >= 25.0:
                content_type_tag = "资料干货型"
            elif comment_pct >= 15.0:
                content_type_tag = "争议讨论型"
            else:
                content_type_tag = "常规内容"
            works.append(
                {
                    "item_id": vid,
                    "title": title,
                    "create_time": _safe_int(base_info.get("CreateTime") or info.get("CreateTime")),
                    "digg": digg,
                    "comment": comment,
                    "collect": collect,
                    "share": share,
                    "collect_pct": collect_pct,
                    "comment_pct": comment_pct,
                    "share_pct": share_pct,
                    "content_type_tag": content_type_tag,
                }
            )

        if not resp.payload.get("HasMore"):
            break
        next_cursor = _safe_int(resp.payload.get("Cursor"))
        if next_cursor <= 0 or next_cursor == max_time:
            break
        max_time = next_cursor

    works.sort(key=lambda x: x["create_time"], reverse=True)
    return works


def _get_account_basics() -> dict[str, Any]:
    """读取当前授权账号昵称、open_id、主页总作品数与真实公开粉丝数"""
    prof = run_cli(["user", "profile"], timeout=20).payload
    user_info = prof.get("UserInfo") or prof
    base_info = user_info.get("BaseInfo") or user_info
    nickname = str(base_info.get("Nickname") or "")
    open_id = str(base_info.get("OpenId") or base_info.get("OpenUserId") or "")
    profile_aweme_count = _safe_int(
        user_info.get("AwemeCount") or base_info.get("AwemeCount") or prof.get("AwemeCount")
    )
    profile_total_favorited = _safe_int(
        user_info.get("TotalFavorited") or base_info.get("TotalFavorited") or prof.get("TotalFavorited")
    )

    fc_resp = run_cli(["user", "follower-count"], timeout=20).payload
    follower_count = _safe_int(fc_resp.get("follower_count"))

    # 兜底从 auth status 读取当前登录账号的真实 open_id（与 comment user.open_uid 同口径）
    if not open_id:
        try:
            auth_payload = run_cli(["auth", "status"], timeout=15).payload
            open_id = str(auth_payload.get("open_id") or "")
        except DouyinCliError:
            pass

    return {
        "nickname": nickname,
        "open_id": open_id,
        "follower_count": follower_count,
        "profile_aweme_count": profile_aweme_count,
        "profile_total_favorited": profile_total_favorited,
    }


def cmd_snapshot(out_dir: Path) -> dict[str, Any]:
    """执行每日涨粉与作品互动快照，输出归因对比与 CSV"""
    snap_dir = out_dir / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)

    today_str = datetime.now().strftime("%Y-%m-%d")
    now_ts = int(time.time())

    account = _get_account_basics()
    works = _fetch_all_my_works()

    # 寻找最近一次历史快照（早于今天）做增长归因对比
    prev_snap: dict[str, Any] | None = None
    prev_date = ""
    for f in sorted(snap_dir.glob("*.json"), reverse=True):
        if f.stem < today_str:
            prev_snap = json.loads(f.read_text(encoding="utf-8"))
            prev_date = f.stem
            break

    # 保存今日快照
    today_snap = {
        "date": today_str,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "account": account,
        "works_count": len(works),
        "works": works,
    }
    today_file = snap_dir / f"{today_str}.json"
    today_file.write_text(json.dumps(today_snap, ensure_ascii=False, indent=2), encoding="utf-8")

    # 计算增长归因
    follower_delta: int | None = None
    top_growing_works: list[dict[str, Any]] = []
    evergreen_works: list[dict[str, Any]] = []

    if prev_snap:
        prev_fc = _safe_int((prev_snap.get("account") or {}).get("follower_count"))
        follower_delta = account["follower_count"] - prev_fc
        prev_map = {str(w["item_id"]): w for w in (prev_snap.get("works") or [])}

        for w in works:
            old = prev_map.get(w["item_id"])
            if old:
                d_digg = w["digg"] - _safe_int(old.get("digg"))
                d_collect = w["collect"] - _safe_int(old.get("collect"))
                d_comment = w["comment"] - _safe_int(old.get("comment"))
                d_share = w["share"] - _safe_int(old.get("share"))
            else:
                d_digg, d_collect, d_comment, d_share = w["digg"], w["collect"], w["comment"], w["share"]

            w["delta_digg"] = d_digg
            w["delta_collect"] = d_collect
            w["delta_comment"] = d_comment
            w["delta_share"] = d_share

            if d_digg > 0 or d_collect > 0 or d_share > 0:
                top_growing_works.append(w)
                # 发布超过 30 天仍持续增长的视为长尾常青视频
                age_days = (now_ts - w["create_time"]) / 86400 if w["create_time"] > 0 else 0
                if age_days >= 30 and (d_digg >= 5 or d_collect >= 3):
                    evergreen_works.append({**w, "age_days": int(age_days)})
    else:
        for w in works:
            w["delta_digg"] = 0
            w["delta_collect"] = 0
            w["delta_comment"] = 0
            w["delta_share"] = 0

    top_growing_works.sort(key=lambda x: (x["delta_digg"] + x["delta_collect"] * 2), reverse=True)

    # 导出 UTF-8 BOM CSV（Windows Excel 直接打开不乱码）
    csv_path = out_dir / f"works_audit_{today_str}.csv"
    fieldnames = [
        "item_id",
        "title",
        "content_type_tag",
        "create_time",
        "digg",
        "comment",
        "collect",
        "share",
        "collect_pct",
        "comment_pct",
        "share_pct",
        "delta_digg",
        "delta_collect",
        "delta_comment",
        "delta_share",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for w in works:
            writer.writerow({k: w.get(k, "") for k in fieldnames})

    diggs = [w["digg"] for w in works]
    total_digg = sum(diggs)
    top3_digg = sum(sorted(diggs, reverse=True)[:3])

    profile_aweme = account.get("profile_aweme_count") or 0
    coverage_note = (
        f"口径说明：user profile 显示主页总作品数 {profile_aweme}，video list 接口实际返回 {len(works)} 条"
        "（差额通常为图文、隐藏/私密作品或接口过滤所致），复盘与归因基于接口可获取样本。"
        if profile_aweme and profile_aweme != len(works)
        else "口径说明：video list 返回作品数与主页一致。"
    )

    return {
        "date": today_str,
        "account": account,
        "compared_with_date": prev_date or None,
        "follower_delta": follower_delta,
        "works_count": len(works),
        "profile_aweme_count": profile_aweme,
        "api_coverage_note": coverage_note,
        "total_digg": total_digg,
        "median_digg": int(statistics.median(diggs)) if diggs else 0,
        "top3_concentration_pct": round(top3_digg / max(total_digg, 1) * 100, 1),
        "top_growing_works": top_growing_works[:10],
        "evergreen_works_30d_plus": evergreen_works[:10],
        "snapshot_file": str(today_file),
        "csv_file": str(csv_path),
    }


def _classify_comment(text: str) -> tuple[str, int]:
    """按商业价值与舆情风险对评论打标并赋优先级分值"""
    for tag, score, pattern in INTENT_RULES:
        if pattern.search(text):
            # 防止正向夸赞（如“不点赞都不行”）误入低级负评，但 P0 道德/AI指控不做豁免
            if tag not in ("severe_risk", "trust_or_ai_doubt") and POSITIVE_PRAISE_GUARD.search(text):
                continue
            return tag, score
    return "general", 10


def cmd_comment_sentinel(
    recent_videos: int,
    comments_per_video: int,
    only_commented: bool = True,
    max_reply_checks: int = 25,
) -> dict[str, Any]:
    """
    自家评论区高意向询盘 / 舆情风险 / 漏回哨兵：
    - 默认仅扫描有评论的作品（only_commented=True），避免最近几条零评论导致空跑。
    - NOTE: v1.0.6 的 comment list 不返回 reply_comment_total 字段，因此对高优先/高赞评论
      主动调用 comment reply-list，通过 user.open_uid 与 nickname 双重校验跳过本人已回复评论。
    """
    account = _get_account_basics()
    my_nickname = account["nickname"]
    my_open_id = account["open_id"]

    all_works = _fetch_all_my_works(max_pages=5)
    if only_commented:
        target_works = [w for w in all_works if w["comment"] > 0][:recent_videos]
    else:
        target_works = all_works[:recent_videos]

    candidates: list[dict[str, Any]] = []
    for w in target_works:
        vid = w["item_id"]
        try:
            c_resp = run_cli(
                [
                    "comment",
                    "list",
                    "--video-id",
                    vid,
                    "--page-size",
                    str(min(50, comments_per_video)),
                    "--page-token",
                    "0",
                ],
                timeout=25,
            )
        except DouyinCliError as err:
            logger.warning("读取作品 %s 评论失败: %s", vid, err)
            continue

        for c in c_resp.payload.get("comments") or []:
            cid = str(c.get("cid") or "")
            text = str(c.get("text") or "").strip()
            if not cid or not text:
                continue
            c_user = c.get("user") or {}
            # 跳过本人自己发的一级评论
            if (my_open_id and str(c_user.get("open_uid") or "") == my_open_id) or (
                my_nickname and str(c_user.get("nickname") or "") == my_nickname
            ):
                continue

            intent_tag, base_score = _classify_comment(text)
            digg = _safe_int(c.get("digg_count"))
            priority_score = base_score + min(digg, 50)
            candidates.append(
                {
                    "priority_score": priority_score,
                    "intent": intent_tag,
                    "requires_human_only": intent_tag in ("severe_risk", "trust_or_ai_doubt", "collab_biz"),
                    "video_id": vid,
                    "video_title": w["title"][:40],
                    "comment_id": cid,
                    "text": text,
                    "digg": digg,
                    "create_time": _safe_int(c.get("create_time")),
                    "reply_checked": False,
                }
            )

    # 先按优先级排序，对前 max_reply_checks 条高优先/高赞评论主动查楼中楼排重
    candidates.sort(key=lambda x: x["priority_score"], reverse=True)
    todo_items: list[dict[str, Any]] = []
    skipped_replied = 0
    reply_checked_count = 0

    for item in candidates:
        already_replied_by_me = False
        if reply_checked_count < max_reply_checks and (item["intent"] != "general" or item["digg"] >= 3):
            try:
                r_resp = run_cli(
                    [
                        "comment",
                        "reply-list",
                        "--video-id",
                        item["video_id"],
                        "--comment-id",
                        item["comment_id"],
                        "--page-size",
                        "20",
                        "--page-token",
                        "0",
                    ],
                    timeout=20,
                )
                reply_checked_count += 1
                item["reply_checked"] = True
                for r in r_resp.payload.get("comments") or []:
                    r_user = r.get("user") or {}
                    if (my_open_id and str(r_user.get("open_uid") or "") == my_open_id) or (
                        my_nickname and str(r_user.get("nickname") or "") == my_nickname
                    ):
                        already_replied_by_me = True
                        break
            except DouyinCliError:
                pass

        if already_replied_by_me:
            skipped_replied += 1
            continue
        todo_items.append(item)

    return {
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "account_nickname": my_nickname,
        "account_open_id_loaded": bool(my_open_id),
        "only_commented_filter": only_commented,
        "videos_scanned": len(target_works),
        "reply_checked_count": reply_checked_count,
        "skipped_already_replied": skipped_replied,
        "pending_count": len(todo_items),
        "high_priority_todos": todo_items[:40],
        "safety_note": "标有 requires_human_only=true（P0 道德/AI质疑/商务合作）的评论必须由本人把关措辞；所有 comment reply 须逐条经用户确认后再传 --yes 执行。",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="抖音商业账号增长归因与评论区舆情哨兵")
    sub = parser.add_subparsers(dest="action", required=True)

    p_snap = sub.add_parser("snapshot", help="采集今日粉丝数与作品互动快照，计算涨粉归因并导出 CSV")
    p_snap.add_argument("--out-dir", type=Path, default=Path("./audit_data"), help="快照与 CSV 输出目录")

    p_cs = sub.add_parser("comment-sentinel", help="扫描自家有评论作品中漏回的高意向询盘/舆情风险/提问")
    p_cs.add_argument("--videos", type=int, default=5, help="最多扫描有评论的 N 条作品（默认 5）")
    p_cs.add_argument("--comments", type=int, default=30, help="每条作品最多扫描评论数（默认 30）")
    p_cs.add_argument("--include-empty", action="store_true", help="包含 0 评论的最新作品（默认自动跳过零评论作品）")

    args = parser.parse_args()
    try:
        if args.action == "snapshot":
            out = cmd_snapshot(args.out_dir)
        elif args.action == "comment-sentinel":
            out = cmd_comment_sentinel(args.videos, args.comments, only_commented=(not args.include_empty))
        else:
            raise ValueError(f"未知动作: {args.action}")
        print(json.dumps(out, ensure_ascii=False, indent=2))
    except DouyinCliError as err:
        print(json.dumps({"ok": False, "error": str(err), "code": err.code}, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
