#!/usr/bin/env python3
import tempfile
from pathlib import Path

from cutgraph import analyze, parse_edl, parse_srt, render


# Test 1: basic parsing and subtitles
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    edl = root / "edit.edl"
    edl.write_text(
        "TITLE: TEST\n"
        "001  AX V C 00:00:00:00 00:00:02:00 01:00:00:00 01:00:02:00\n"
        "002  BX V C 00:00:00:00 00:00:03:00 01:00:02:00 01:00:05:00\n",
        encoding="utf-8",
    )
    srt = root / "film.srt"
    srt.write_text("1\n01:00:01,000 --> 01:00:03,000\nHello there\n", encoding="utf-8")
    report = analyze(parse_edl(edl, 24), parse_srt(srt))
    assert [event["duration_seconds"] for event in report["events"]] == [2.0, 3.0]
    assert [event["subtitle_words"] for event in report["events"]] == [2, 2]
    assert report["summary"]["median_shot_seconds"] == 2.5
    assert "median 2.50s" in render(report)

# Test 2: demo file parsing and structure
demo_edl = Path(__file__).with_name("demo") / "feature.edl"
demo_srt = Path(__file__).with_name("demo") / "feature.srt"
if demo_edl.exists() and demo_srt.exists():
    report = analyze(parse_edl(demo_edl, 24), parse_srt(demo_srt))
    # Check 120 cuts
    assert report["summary"]["shots"] == 120, f"Expected 120 cuts, got {report['summary']['shots']}"
    # Check per-act table exists and has 3 acts
    assert "acts" in report, "Report should contain 'acts' key"
    assert len(report["acts"]) == 3, f"Expected 3 acts, got {len(report['acts'])}"
    # Verify act names
    act_names = [act["name"] for act in report["acts"]]
    assert act_names == ["Act 1", "Act 2", "Act 3"], f"Unexpected act names: {act_names}"
    # Check HTML contains act table
    html = render(report)
    assert "Per-Act Average Shot Length" in html, "HTML should contain act table header"
    assert "Act 1" in html, "HTML should contain Act 1"
    assert "Act 2" in html, "HTML should contain Act 2"
    assert "Act 3" in html, "HTML should contain Act 3"

print("CutGraph check passed")
