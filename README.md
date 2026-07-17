# CutGraph

Read an EDL and subtitles; chart a film's cutting rhythm, shot lengths, and dialogue density in one HTML report. A film editor's micro-view of pacing across acts.

## Run

```sh
python cutgraph.py edit.edl --subtitles film.srt --fps 24 --out cutgraph.html
```

## Output

A self-contained HTML report showing:
- Per-act average shot length (act boundaries at 25% and 75% of timeline)
- All shots with reel, timecode, duration, and dialogue word count
- Bar chart of shot rhythm, median shot length, cuts per minute

## Check

```sh
python test_cutgraph.py
```

## The fine print

The tool supports ordinary cut-event lines (`C`) and non-drop-frame timecode only. It does not interpret dissolves, speed effects, nested timelines, or proprietary NLE project files.

[View a complete sample report.](https://josephbsmith.com/cutgraph)

MIT licensed.
