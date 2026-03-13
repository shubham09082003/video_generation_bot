"""
Stage 3: Download generated videos, burn captions with ffmpeg, and save cost report.
"""

import json
import os
import subprocess
import textwrap
from datetime import datetime, timezone

from openai import OpenAI


COST_WEB_SEARCH = 0.03
COST_SORA_12S = 0.15


def _escape_ffmpeg(text: str) -> str:
    """Escape text for ffmpeg drawtext filter."""
    # ffmpeg drawtext needs these chars escaped
    for ch in ["\\", "'", '"', ":", "%", "{", "}"]:
        text = text.replace(ch, f"\\{ch}")
    return text


def _burn_captions(input_path: str, output_path: str, news_item: dict) -> bool:
    """Burn clean crisp captions onto the video using ffmpeg drawtext."""

    title = news_item["title"]
    summary = news_item["summary"]
    source = news_item["source"]

    summary_lines = textwrap.wrap(summary, width=35)
    title_lines = textwrap.wrap(title, width=30)

    filters = []

    # Source tag at top throughout
    filters.append(
        f"drawtext=text='{_escape_ffmpeg(source)}'"
        f":fontsize=28:fontcolor=white@0.7"
        f":x=(w-text_w)/2:y=60"
        f":enable='between(t,0,12)'"
    )

    # Title at bottom, first 4 seconds
    for j, line in enumerate(title_lines):
        y_pos = 120 + (len(title_lines) - 1 - j) * 60
        filters.append(
            f"drawtext=text='{_escape_ffmpeg(line)}'"
            f":fontsize=48:fontcolor=white"
            f":borderw=3:bordercolor=black@0.8"
            f":x=(w-text_w)/2:y=h-{y_pos}"
            f":enable='between(t,0,4)'"
        )

    # Summary lines rotating from 4s onward
    if summary_lines:
        time_per_line = 8.0 / max(len(summary_lines), 1)
        for i, line in enumerate(summary_lines):
            start_t = 4.0 + i * time_per_line
            end_t = start_t + time_per_line
            filters.append(
                f"drawtext=text='{_escape_ffmpeg(line)}'"
                f":fontsize=44:fontcolor=white"
                f":borderw=3:bordercolor=black@0.8"
                f":x=(w-text_w)/2:y=h-150"
                f":enable='between(t,{start_t:.1f},{end_t:.1f})'"
            )

    filter_str = ",".join(filters)

    try:
        result = subprocess.run(
            [
                "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg", "-y",
                "-i", input_path,
                "-vf", filter_str,
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "20",
                "-c:a", "copy",
                output_path,
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            print(f"    ffmpeg caption error: {result.stderr[:500]}")
            return False
        return True
    except Exception as e:
        print(f"    ffmpeg exception: {e}")
        return False


def save_outputs(
    client: OpenAI,
    news_items: list[dict],
    video_results: list[dict],
    base_dir: str = "output",
) -> str:
    """Download videos, burn captions, and save cost report."""

    timestamp = datetime.now(timezone.utc)
    dir_name = timestamp.strftime("%Y-%m-%d_%H-%M")
    output_dir = os.path.join(base_dir, dir_name)
    os.makedirs(output_dir, exist_ok=True)

    print(f"\nSaving outputs to: {output_dir}")

    video_files = []
    total_video_cost = 0.0

    for result in video_results:
        idx = result["index"]
        raw_filename = f"video_{idx}_raw.mp4"
        final_filename = f"video_{idx}.mp4"
        raw_path = os.path.join(output_dir, raw_filename)
        final_path = os.path.join(output_dir, final_filename)

        if result.get("video_id"):
            try:
                print(f"  Downloading video {idx}...")
                response = client.videos.download_content(result["video_id"])
                response.write_to_file(raw_path)

                raw_size = os.path.getsize(raw_path)
                print(f"  Downloaded: {raw_filename} ({raw_size / 1024 / 1024:.1f} MB)")

                # Find matching news item for captions
                news_item = news_items[idx - 1] if idx <= len(news_items) else news_items[0]

                # Burn captions
                print(f"  Burning captions...")
                caption_ok = _burn_captions(raw_path, final_path, news_item)

                if caption_ok:
                    os.remove(raw_path)
                    file_size = os.path.getsize(final_path)
                    print(f"  Final: {final_filename} ({file_size / 1024 / 1024:.1f} MB)")
                else:
                    # Captions failed — use raw video
                    os.rename(raw_path, final_path)
                    file_size = os.path.getsize(final_path)
                    print(f"  Captions failed, using raw: {final_filename}")

                video_files.append({
                    "file": final_filename,
                    "news_title": result["news_title"],
                    "news_category": result["news_category"],
                    "duration_seconds": result["duration_seconds"],
                    "resolution": result["resolution"],
                    "file_size_mb": round(file_size / 1024 / 1024, 2),
                    "generation_cost_usd": COST_SORA_12S,
                    "captions": "burned" if caption_ok else "none",
                    "status": "success",
                })
                total_video_cost += COST_SORA_12S

            except Exception as e:
                print(f"  ERROR downloading video {idx}: {e}")
                video_files.append({
                    "file": final_filename,
                    "news_title": result["news_title"],
                    "generation_cost_usd": COST_SORA_12S,
                    "status": "download_failed",
                    "error": str(e),
                })
                total_video_cost += COST_SORA_12S
        else:
            video_files.append({
                "file": final_filename,
                "news_title": result["news_title"],
                "generation_cost_usd": 0.0,
                "status": "generation_failed",
                "error": result.get("error", "Unknown error"),
            })

    # Save news data
    news_file = os.path.join(output_dir, "news_data.json")
    with open(news_file, "w") as f:
        json.dump(news_items, f, indent=2)
    print(f"  Saved: news_data.json")

    # Cost report
    total_cost = COST_WEB_SEARCH + total_video_cost
    num_videos = max(len(video_files), 1)

    cost_report = {
        "timestamp": timestamp.isoformat(),
        "summary": {
            "total_videos_requested": len(video_results),
            "total_videos_generated": sum(1 for v in video_files if v["status"] == "success"),
            "total_cost_usd": round(total_cost, 4),
            "search_cost_usd": COST_WEB_SEARCH,
            "video_generation_cost_usd": round(total_video_cost, 4),
            "avg_cost_per_video_usd": round(total_video_cost / num_videos, 4),
        },
        "videos": video_files,
        "config": {
            "video_duration_seconds": 12,
            "video_resolution": "1080x1920",
            "video_model": "sora-2-pro",
            "search_model": "gpt-4o",
            "news_source": "openai_web_search",
            "captions": "ffmpeg_burned",
        },
    }

    cost_file = os.path.join(output_dir, "cost_report.json")
    with open(cost_file, "w") as f:
        json.dump(cost_report, f, indent=2)
    print(f"  Saved: cost_report.json")

    print(f"\n{'='*50}")
    print(f"COST SUMMARY")
    print(f"{'='*50}")
    print(f"  Web search:       ${COST_WEB_SEARCH:.4f}")
    print(f"  Video generation: ${total_video_cost:.4f}")
    print(f"  TOTAL:            ${total_cost:.4f}")
    print(f"  Per video avg:    ${total_video_cost / num_videos:.4f}")
    print(f"{'='*50}")

    return output_dir
