#!/usr/bin/env python3
"""Generate a deterministic World Extend 1-4 pack allocation.

This script only reads the current APK and writes planning reports. It does not
modify songlist, packlist, unlocks, APK contents, or the server library.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import zipfile
from datetime import datetime, timezone
from pathlib import Path


WORK_ROOT = Path(__file__).resolve().parent
DEFAULT_APK = (
    WORK_ROOT / "output" / "Arcaea-Local-Final-ButtonFix3-Previews-aligned.apk"
)
DEFAULT_JSON = WORK_ROOT / "output" / "WorldExtend-Pack-Plan.json"
DEFAULT_MARKDOWN = WORK_ROOT / "output" / "WorldExtend-Pack-Plan.md"

PACK_IDS = ["extend", "extend_2", "extend_3", "extend_4"]
PACK_NAMES = ["World Extend 1", "World Extend 2", "World Extend 3", "World Extend 4"]

# The two pools are deliberately split into overlapping difficulty windows.
# Every pack therefore contains both directly playable songs and download songs,
# while the later packs remain clearly harder overall.
LOCAL_COUNTS = [30, 17, 13, 6]
REMOTE_COUNTS = [18, 31, 35, 43]

# Keep 11.0 tiles in the earlier packs, then introduce 11.7, 12.0 and the
# 12.7+ tail in order. This makes the maximum, quartiles, median and mean all
# rise across WE1-WE4 while every pack still has local and remote songs.
REMOTE_BAND_QUOTAS = {
    11.0: [18, 15, 10, 14],
    11.7: [0, 13, 0, 0],
    12.0: [0, 3, 15, 0],
    "12.7+": [0, 0, 10, 29],
}

ORIGINAL_SONG_IDS = frozenset(
    """
    arcahv
    brandnewworld
    caramelpop
    chronostasis
    clotho
    dandelion
    dematerialized
    dement
    dialnote
    epicurus
    fairytale
    grimheart
    infinityheaven
    inkarusi
    jingle
    lostcivilization
    oblivia
    onelastdrive
    purgatorium
    reinvent
    remindthesouls
    rise
    sakurafubuki
    satisfaction
    sayonarahatsukoi
    senkyou
    shadesoflight
    snowwhite
    theformula
    vexaria
    worldexecuteme
    """.split()
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def read_apk_json(apk: zipfile.ZipFile, name: str) -> dict:
    with apk.open(name) as stream:
        return json.load(stream)


def chart_constant(difficulty: dict) -> float | None:
    rating = difficulty.get("rating")
    if rating is None or int(rating) < 0:
        return None
    constant = float(rating)
    if difficulty.get("ratingPlus"):
        constant += 0.7
    return round(constant, 1)


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def make_song_record(song: dict) -> dict | None:
    constants = [
        value
        for difficulty in song.get("difficulties", [])
        if (value := chart_constant(difficulty)) is not None
    ]
    if not constants:
        return None

    title = song.get("title_localized", {}).get("en") or song["id"]
    return {
        "song_id": str(song["id"]),
        "name": str(title),
        "download_required": song.get("remote_dl") is True,
        "peak_constant": round(max(constants), 1),
        "mean_constant": round(statistics.fmean(constants), 3),
        "high_chart_count": sum(value >= 11 for value in constants),
        "chart_count": len(constants),
        "chart_constants": sorted(constants, reverse=True),
    }


def pool_sort_key(song: dict) -> tuple:
    # Easier ties go first; contiguous slices then make later packs harder.
    return (
        song["peak_constant"],
        song["mean_constant"],
        song["high_chart_count"],
        song["chart_count"],
        song["song_id"].casefold(),
    )


def describe_pack(songs: list[dict]) -> dict:
    peaks = [song["peak_constant"] for song in songs]
    bands = {
        "8.7-9.7": sum(8.7 <= value < 10 for value in peaks),
        "10.0-10.7": sum(10 <= value < 11 for value in peaks),
        "11.0": sum(value == 11 for value in peaks),
        "11.7-12.7": sum(11.7 <= value < 13 for value in peaks),
        "13.0-15.0": sum(value >= 13 for value in peaks),
    }
    return {
        "song_count": len(songs),
        "local_song_count": sum(not song["download_required"] for song in songs),
        "remote_song_count": sum(song["download_required"] for song in songs),
        "difficulty": {
            "minimum": round(min(peaks), 1),
            "q1": round(percentile(peaks, 0.25), 1),
            "median": round(percentile(peaks, 0.50), 1),
            "q3": round(percentile(peaks, 0.75), 1),
            "maximum": round(max(peaks), 1),
            "mean": round(statistics.fmean(peaks), 3),
        },
        "peak_rating_bands": bands,
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# World Extend 1-4 分曲包方案",
        "",
        "本文件由 `plan-worldextend-packs.py` 生成，仅用于确认最终曲包分配；"
        "尚未修改 APK 或服务端曲库。",
        "",
        f"- 候选新增歌曲：{report['candidate_count']}",
        f"- 原有歌曲保持不变：{report['unchanged_original_count']}",
        "- 下载规则：歌曲级 `remote_dl`，不会按曲包整包下载",
        "- 曲包规则：歌曲 `purchase` 等于所属曲包 ID、`world_unlock=false`",
        "",
        "## 汇总",
        "",
        "| 曲包 | 数量 | 免下载 | 需下载 | 最低 | Q1 | 中位数 | Q3 | 最高 | 均值 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for pack in report["packs"]:
        stats = pack["difficulty"]
        lines.append(
            f"| {pack['display_name']} | {pack['song_count']} | "
            f"{pack['local_song_count']} | {pack['remote_song_count']} | "
            f"{stats['minimum']:.1f} | {stats['q1']:.1f} | "
            f"{stats['median']:.1f} | {stats['q3']:.1f} | "
            f"{stats['maximum']:.1f} | {stats['mean']:.3f} |"
        )

    lines.extend(
        [
            "",
            "## 固定分配规则",
            "",
            f"- 免下载歌曲池拆分数量：`{LOCAL_COUNTS}`",
            f"- 需下载歌曲池拆分数量：`{REMOTE_COUNTS}`",
            "- 免下载池按最高定数、平均定数、高难谱数量、曲目 ID 排序后连续切片。",
            "- 需下载池按定数档配额分配；11.0 主要进入 WE1-WE3，"
            "11.7、12.0 和 12.7 以上的重心逐步后移。",
            "- 最先的低难曲和高难曲进入 WE1，最后的进入 WE4。",
            "- 全局最难曲强制位于 WE4。",
            "",
            "## 验收结果",
            "",
        ]
    )
    for name, passed in report["checks"].items():
        lines.append(f"- {'通过' if passed else '失败'}：`{name}`")

    for pack in report["packs"]:
        lines.extend(
            [
                "",
                f"## {pack['display_name']}",
                "",
                f"`{pack['pack_id']}` · {pack['song_count']} 首 · "
                f"免下载 {pack['local_song_count']} 首 · "
                f"需下载 {pack['remote_song_count']} 首",
                "",
                "| # | 歌曲 | ID | 下载 | 最高 | 平均 | 谱面定数 |",
                "|---:|---|---|:---:|---:|---:|---|",
            ]
        )
        ordered = sorted(
            pack["songs"],
            key=lambda song: (
                -song["peak_constant"],
                -song["mean_constant"],
                song["name"].casefold(),
            ),
        )
        for index, song in enumerate(ordered, 1):
            charts = ", ".join(f"{value:.1f}" for value in song["chart_constants"])
            download = "下载" if song["download_required"] else "本地"
            lines.append(
                f"| {index} | {song['name']} | `{song['song_id']}` | "
                f"{download} | {song['peak_constant']:.1f} | "
                f"{song['mean_constant']:.3f} | {charts} |"
            )
    lines.append("")
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-apk", type=Path, default=DEFAULT_APK)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output-markdown", type=Path, default=DEFAULT_MARKDOWN)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_apk = args.input_apk.resolve()
    output_json = args.output_json.resolve()
    output_markdown = args.output_markdown.resolve()

    with zipfile.ZipFile(input_apk, "r") as apk:
        songlist = read_apk_json(apk, "assets/songs/songlist")

    all_songs = songlist.get("songs", [])
    all_ids = {str(song.get("id", "")) for song in all_songs}
    missing_originals = sorted(ORIGINAL_SONG_IDS - all_ids)
    if missing_originals:
        raise RuntimeError(f"Original songs missing: {missing_originals}")

    candidates = []
    for song in all_songs:
        if str(song.get("id", "")) in ORIGINAL_SONG_IDS:
            continue
        record = make_song_record(song)
        if record is not None:
            candidates.append(record)

    if len(candidates) != 193:
        raise RuntimeError(f"Expected 193 candidates, got {len(candidates)}")

    local_pool = sorted(
        (song for song in candidates if not song["download_required"]),
        key=pool_sort_key,
    )
    remote_pool = sorted(
        (song for song in candidates if song["download_required"]),
        key=pool_sort_key,
    )
    if len(local_pool) != 66 or len(remote_pool) != 127:
        raise RuntimeError(
            f"Unexpected pool sizes: local={len(local_pool)}, "
            f"remote={len(remote_pool)}"
        )
    if sum(LOCAL_COUNTS) != len(local_pool):
        raise RuntimeError("LOCAL_COUNTS does not cover the local pool")
    if sum(REMOTE_COUNTS) != len(remote_pool):
        raise RuntimeError("REMOTE_COUNTS does not cover the remote pool")

    packs = []
    local_cursor = 0
    remote_by_band = {
        11.0: sorted(
            (song for song in remote_pool if song["peak_constant"] == 11.0),
            key=pool_sort_key,
        ),
        11.7: sorted(
            (song for song in remote_pool if song["peak_constant"] == 11.7),
            key=pool_sort_key,
        ),
        12.0: sorted(
            (song for song in remote_pool if song["peak_constant"] == 12.0),
            key=pool_sort_key,
        ),
        "12.7+": sorted(
            (song for song in remote_pool if song["peak_constant"] >= 12.7),
            key=pool_sort_key,
        ),
    }
    for band, quotas in REMOTE_BAND_QUOTAS.items():
        if sum(quotas) != len(remote_by_band[band]):
            raise RuntimeError(
                f"Remote band {band} quota mismatch: "
                f"expected {len(remote_by_band[band])}, got {sum(quotas)}"
            )

    remote_band_cursors = {band: 0 for band in REMOTE_BAND_QUOTAS}
    for index, (pack_id, name, local_count, remote_count) in enumerate(
        zip(PACK_IDS, PACK_NAMES, LOCAL_COUNTS, REMOTE_COUNTS)
    ):
        pack_remote_songs = []
        for band, quotas in REMOTE_BAND_QUOTAS.items():
            cursor = remote_band_cursors[band]
            quota = quotas[index]
            pack_remote_songs.extend(
                remote_by_band[band][cursor : cursor + quota]
            )
            remote_band_cursors[band] += quota
        if len(pack_remote_songs) != remote_count:
            raise RuntimeError(
                f"{pack_id} expected {remote_count} remote songs, "
                f"got {len(pack_remote_songs)}"
            )
        pack_songs = (
            local_pool[local_cursor : local_cursor + local_count]
            + pack_remote_songs
        )
        local_cursor += local_count
        packs.append(
            {
                "order": index + 1,
                "pack_id": pack_id,
                "display_name": name,
                "set_membership": pack_id,
                "purchase": pack_id,
                "world_unlock": False,
                **describe_pack(pack_songs),
                "songs": pack_songs,
            }
        )

    assigned_ids = [
        song["song_id"] for pack in packs for song in pack["songs"]
    ]
    candidate_ids = {song["song_id"] for song in candidates}
    hardest = max(candidates, key=lambda song: (song["peak_constant"], song["mean_constant"]))
    hardest_pack = next(
        pack for pack in packs if any(song["song_id"] == hardest["song_id"] for song in pack["songs"])
    )
    means = [pack["difficulty"]["mean"] for pack in packs]
    q1s = [pack["difficulty"]["q1"] for pack in packs]
    medians = [pack["difficulty"]["median"] for pack in packs]
    q3s = [pack["difficulty"]["q3"] for pack in packs]
    maxima = [pack["difficulty"]["maximum"] for pack in packs]
    counts = [pack["song_count"] for pack in packs]

    checks = {
        "候选歌曲全部且仅分配一次": (
            len(assigned_ids) == len(set(assigned_ids)) == len(candidates)
            and set(assigned_ids) == candidate_ids
        ),
        "曲包数量差不超过1": max(counts) - min(counts) <= 1,
        "每包同时包含免下载和需下载歌曲": all(
            pack["local_song_count"] > 0 and pack["remote_song_count"] > 0
            for pack in packs
        ),
        "曲包均难度严格递增": all(
            left < right for left, right in zip(means, means[1:])
        ),
        "曲包Q1严格递增": all(
            left < right for left, right in zip(q1s, q1s[1:])
        ),
        "曲包中位难度严格递增": all(
            left < right for left, right in zip(medians, medians[1:])
        ),
        "曲包Q3严格递增": all(
            left < right for left, right in zip(q3s, q3s[1:])
        ),
        "曲包最高定数严格递增": all(
            left < right for left, right in zip(maxima, maxima[1:])
        ),
        "全局最难曲位于extend_4": hardest_pack["pack_id"] == "extend_4",
    }

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input_apk": str(input_apk),
        "input_apk_sha256": sha256_file(input_apk),
        "scope": "planning_only",
        "candidate_count": len(candidates),
        "unchanged_original_count": len(ORIGINAL_SONG_IDS),
        "assignment_policy": {
            "candidate_source": "all added songs excluding the 31 original IDs",
            "download_rule": "remote_dl is retained per song",
            "difficulty_primary": "maximum displayed chart constant",
            "local_pool_counts": LOCAL_COUNTS,
            "remote_pool_counts": REMOTE_COUNTS,
            "tie_breaker_order": [
                "peak constant ascending",
                "mean constant ascending",
                "high-chart count ascending",
                "chart count ascending",
                "song ID casefold ascending",
            ],
        },
        "hardest_song": {
            **hardest,
            "pack_id": hardest_pack["pack_id"],
        },
        "packs": packs,
        "checks": checks,
    }

    if not all(checks.values()):
        print(
            json.dumps(
                [
                    {
                        "pack_id": pack["pack_id"],
                        "difficulty": pack["difficulty"],
                        "bands": pack["peak_rating_bands"],
                    }
                    for pack in packs
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        raise RuntimeError(
            "Pack plan failed validation: "
            + ", ".join(name for name, passed in checks.items() if not passed)
        )

    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    output_markdown.write_text(render_markdown(report), encoding="utf-8")
    print(
        json.dumps(
            {
                "packs": [
                    {
                        "pack_id": pack["pack_id"],
                        "songs": pack["song_count"],
                        "local": pack["local_song_count"],
                        "remote": pack["remote_song_count"],
                        **pack["difficulty"],
                    }
                    for pack in packs
                ],
                "hardest": report["hardest_song"],
                "checks": checks,
                "json": str(output_json),
                "markdown": str(output_markdown),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
