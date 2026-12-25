"""Build the standalone replay page for the paired Orin recordings."""

from pathlib import Path
import sys, base64, json
from multi_report import read, span, pct, mean


def pack(root):
    folders = [root / "kitchen01", *sorted(root.glob("kitchen-*"))]
    if len(folders) != 3:
        raise ValueError("Expected the three recorded sessions")
    results = []
    for folder in folders:
        plan = json.loads((folder / "plan.json").read_text(encoding="utf8"))
        motion = json.loads((folder / "moves.json").read_text(encoding="utf8"))
        groups = []
        for m in "XG":
            stats = next(
                row for row in read(folder, "pantry_metrics") if row["mode"] == m
            )
            frames = [row for row in read(folder, "frames") if row["trial"].endswith(m)]
            stats.update(
                capture=pct(span(frames, "captured", "due")),
                service=mean(span(frames, "end", "start")),
            )
            groups.append(stats)
        results.append(
            dict(
                plan=plan, groups=groups, steps=[v for v in motion if v["mode"] == "G"]
            )
        )
    return results


if __name__ == "__main__":
    video = Path(sys.argv[2])
    html = Path(__file__).with_name("pantry_review.html").read_text(encoding="utf8")
    data = json.dumps(pack(Path(sys.argv[1])), ensure_ascii=False).replace(
        "<", "\\u003c"
    )
    html = html.replace("/*results*/", data).replace(
        "VIDEO_DATA", base64.b64encode(video.read_bytes()).decode("ascii")
    )
    video.with_suffix(".html").write_bytes(html.encode("utf8"))
