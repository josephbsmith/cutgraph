#!/usr/bin/env python3
"""Cut-rhythm and subtitle-density report for CMX 3600 EDL files."""

from __future__ import annotations

import argparse
import html
import re
import statistics
from pathlib import Path
from typing import Any


EVENT = re.compile(
    r"^\s*(\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s+"
    r"(\d\d:\d\d:\d\d[:;]\d\d)\s+(\d\d:\d\d:\d\d[:;]\d\d)\s+"
    r"(\d\d:\d\d:\d\d[:;]\d\d)\s+(\d\d:\d\d:\d\d[:;]\d\d)"
)


def tc_seconds(value: str, fps: float) -> float:
    if ";" in value:
        raise ValueError("drop-frame timecode is not supported in v1")
    hours, minutes, seconds, frames = map(int, value.split(":"))
    return hours * 3600 + minutes * 60 + seconds + frames / fps


def parse_edl(path: str | Path, fps: float) -> list[dict[str, Any]]:
    events = []
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        match = EVENT.match(line)
        if not match:
            continue
        number, reel, track, transition, src_in, src_out, rec_in, rec_out = match.groups()
        if transition != "C":
            continue
        start, end = tc_seconds(rec_in, fps), tc_seconds(rec_out, fps)
        if end < start:
            raise ValueError(f"{path}:{line_number}: record out precedes record in")
        events.append(
            {
                "event": number,
                "reel": reel,
                "track": track,
                "source_in": src_in,
                "source_out": src_out,
                "record_in": rec_in,
                "record_out": rec_out,
                "start_seconds": start,
                "end_seconds": end,
                "duration_seconds": end - start,
            }
        )
    if not events:
        raise ValueError(f"no cut events found in {path}")
    return events


def srt_seconds(value: str) -> float:
    hours, minutes, rest = value.split(":")
    seconds, millis = rest.split(",")
    return int(hours) * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000


def parse_srt(path: str | Path) -> list[dict[str, Any]]:
    blocks = re.split(r"\n\s*\n", Path(path).read_text(encoding="utf-8-sig").strip())
    captions = []
    for block in blocks:
        lines = block.splitlines()
        timing = next((line for line in lines if " --> " in line), None)
        if not timing:
            continue
        position = lines.index(timing)
        start, end = timing.split(" --> ", 1)
        text = re.sub(r"<[^>]+>", "", " ".join(lines[position + 1 :])).strip()
        captions.append({"start": srt_seconds(start), "end": srt_seconds(end), "text": text})
    return captions


def analyze(events: list[dict[str, Any]], captions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    captions = captions or []
    for event in events:
        overlapping = [c for c in captions if c["start"] < event["end_seconds"] and c["end"] > event["start_seconds"]]
        event["subtitle_count"] = len(overlapping)
        event["subtitle_words"] = sum(len(re.findall(r"\b\w+\b", c["text"])) for c in overlapping)
    durations = [event["duration_seconds"] for event in events]
    timeline_start = min(event["start_seconds"] for event in events)
    timeline_end = max(event["end_seconds"] for event in events)
    timeline_length = timeline_end - timeline_start

    # Compute per-act statistics (act boundaries at 25%/75% of timeline)
    act1_end = timeline_start + timeline_length * 0.25
    act2_end = timeline_start + timeline_length * 0.75

    acts = [
        {"boundary": act1_end, "shots": [], "name": "Act 1"},
        {"boundary": act2_end, "shots": [], "name": "Act 2"},
        {"boundary": float("inf"), "shots": [], "name": "Act 3"},
    ]

    for event in events:
        shot_start = event["start_seconds"]
        for act in acts:
            if shot_start < act["boundary"]:
                act["shots"].append(event["duration_seconds"])
                break

    act_stats = []
    for act in acts:
        if act["shots"]:
            act_stats.append({
                "name": act["name"],
                "shots": len(act["shots"]),
                "average_seconds": statistics.fmean(act["shots"]),
            })

    return {
        "events": events,
        "summary": {
            "shots": len(events),
            "timeline_seconds": timeline_length,
            "average_shot_seconds": statistics.fmean(durations),
            "median_shot_seconds": statistics.median(durations),
            "cuts_per_minute": (len(events) - 1) / (timeline_length / 60) if timeline_length else 0,
        },
        "acts": act_stats,
    }


def render(report: dict[str, Any]) -> str:
    summary = report["summary"]
    acts = report.get("acts", [])

    # Render main event table
    rows = []
    for event in report["events"]:
        width = max(4, min(100, event["duration_seconds"] * 8))
        rows.append(
            "<tr>"
            f"<td>{html.escape(event['event'])}</td><td>{html.escape(event['reel'])}</td>"
            f"<td>{event['record_in']}</td><td>{event['duration_seconds']:.2f}s</td>"
            f"<td><span class='bar' style='width:{width}px'></span></td>"
            f"<td>{event['subtitle_words']}</td></tr>"
        )

    # Render per-act table
    act_rows = []
    for act in acts:
        act_rows.append(
            f"<tr><td>{html.escape(act['name'])}</td><td>{act['shots']}</td>"
            f"<td>{act['average_seconds']:.2f}</td></tr>"
        )

    act_table = ""
    if act_rows:
        act_table = (
            "<h2>Per-Act Average Shot Length</h2>"
            "<table><thead><tr><th>Act</th><th>Shots</th><th>Average Length (s)</th></tr></thead>"
            f"<tbody>{''.join(act_rows)}</tbody></table>"
        )

    return f"""<!doctype html><meta charset="utf-8"><title>CutGraph</title>
<style>body{{font:16px system-ui;max-width:960px;margin:2rem auto;padding:0 1rem}}table{{border-collapse:collapse;width:100%}}th,td{{padding:.45rem;border-bottom:1px solid #ddd;text-align:left}}.bar{{display:inline-block;height:.8rem;background:#315efb}}</style>
<h1>CutGraph</h1><p>{summary['shots']} shots · median {summary['median_shot_seconds']:.2f}s · {summary['cuts_per_minute']:.1f} cuts/min</p>
{act_table}
<h2>Shots</h2>
<table><thead><tr><th>Event</th><th>Reel</th><th>Record in</th><th>Duration</th><th>Rhythm</th><th>Subtitle words</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edl")
    parser.add_argument("--subtitles")
    parser.add_argument("--fps", type=float, default=24)
    parser.add_argument("--out", default="cutgraph.html")
    args = parser.parse_args()
    if args.fps <= 0:
        parser.error("fps must be positive")
    captions = parse_srt(args.subtitles) if args.subtitles else []
    report = analyze(parse_edl(args.edl, args.fps), captions)
    Path(args.out).write_text(render(report), encoding="utf-8")
    print(f"wrote {report['summary']['shots']} shots to {args.out}")


if __name__ == "__main__":
    main()

