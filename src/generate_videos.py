"""
Stage 2: Generate single 12-second portrait video using OpenAI Sora API.
Full-screen presenter talking to camera about AI news/tools.
Designed for YouTube Shorts / Instagram Reels (9:16 portrait).
"""

import time
from openai import OpenAI


BACKGROUNDS = [
    (
        "a bright modern minimalist office with large floor-to-ceiling windows, "
        "soft warm natural sunlight streaming in, clean white walls, a few green plants, "
        "blurred city skyline visible through the windows"
    ),
    (
        "a cozy modern studio with warm soft lighting, light wooden desk, "
        "a bookshelf with colorful books softly blurred in the background, "
        "warm amber and cream tones throughout"
    ),
    (
        "a trendy modern co-working space with soft pastel colors, "
        "warm golden hour lighting, soft bokeh lights in the background, "
        "clean and airy atmosphere with mint green and white tones"
    ),
    (
        "a sleek modern living room with soft natural light, "
        "a large window showing a blurred garden view, warm neutral tones, "
        "soft beige and white decor, calm and inviting atmosphere"
    ),
    (
        "a bright rooftop terrace with soft morning light, "
        "blurred city skyline in the background, clean modern furniture, "
        "warm golden tones, fresh and energetic atmosphere"
    ),
]


def _build_prompt(news_item: dict, bg_index: int) -> str:
    """Build a single complete prompt for one 12-second video."""

    title = news_item["title"]
    summary = news_item["summary"]
    source = news_item["source"]
    background = BACKGROUNDS[bg_index % len(BACKGROUNDS)]

    prompt = (
        f"A vertical 9:16 video of a charismatic professional male presenter in his "
        f"early 30s talking directly to camera. He fills the full frame from waist up. "
        f"He wears a casual smart outfit — a fitted dark henley or crew neck shirt. "
        f"He has a warm, friendly, confident energy like a popular tech YouTuber.\n\n"

        f"BACKGROUND: {background}. The background is smooth and slightly blurred "
        f"(shallow depth of field) to keep focus on the presenter.\n\n"

        f"The presenter speaks energetically and naturally to the camera for the "
        f"entire 12 seconds. He uses expressive hand gestures throughout. "
        f"He looks directly into the lens with a genuine, engaging expression.\n\n"

        f"WHAT HE COVERS IN ORDER:\n"
        f"- First 4 seconds: He introduces the topic '{title}' with excitement, "
        f"explaining what happened.\n"
        f"- Next 4 seconds: He explains why it matters and who benefits. "
        f"He counts key points on his fingers.\n"
        f"- Final 4 seconds: He shares the key takeaway and wraps up with "
        f"a confident nod and smile.\n\n"

        f"The full story: {summary}\n\n"

        f"There is NO text, NO captions, NO titles, NO overlays on screen at all. "
        f"The video is ONLY the presenter talking against the background. "
        f"Clean frame with nothing written on it.\n\n"

        f"The video has content for the ENTIRE 12 seconds. The presenter never "
        f"stops talking or gesturing. No empty moments, no dead air.\n\n"

        f"Style: Natural, authentic, like a real person filming a YouTube Short. "
        f"Warm lighting, smooth camera with slight natural handheld feel. "
        f"Professional and family-friendly content only."
    )

    return prompt


def _wait_for_video(client: OpenAI, video_id: str, timeout: int = 600) -> dict:
    """Poll until video job completes or fails."""
    start = time.time()
    while time.time() - start < timeout:
        video = client.videos.retrieve(video_id)
        status = video.status
        if status == "completed":
            return video
        elif status == "failed":
            raise Exception(f"Video generation failed: {getattr(video, 'error', 'unknown error')}")
        print(f"    Status: {status}... waiting")
        time.sleep(10)
    raise TimeoutError(f"Video {video_id} did not complete within {timeout}s")


def generate_videos(client: OpenAI, news_items: list[dict], max_videos: int = 3) -> list[dict]:
    """Generate a single 12-second video per news item using Sora."""

    results = []
    items_to_process = news_items[:max_videos]

    for i, item in enumerate(items_to_process):
        print(f"\nGenerating video {i+1}/{len(items_to_process)}: {item['title']}...")

        prompt = _build_prompt(item, bg_index=i)

        try:
            video_job = client.videos.create(
                model="sora-2-pro",
                prompt=prompt,
                size="1080x1920",
                seconds="12",
            )

            video_id = video_job.id
            print(f"  Job created: {video_id}")

            _wait_for_video(client, video_id)

            results.append({
                "index": i + 1,
                "news_title": item["title"],
                "news_category": item["category"],
                "video_id": video_id,
                "prompt_used": prompt,
                "duration_seconds": 12,
                "resolution": "1080x1920",
            })
            print(f"  Video {i+1} generated successfully.")

        except Exception as e:
            print(f"  ERROR: {e}")
            results.append({
                "index": i + 1,
                "news_title": item["title"],
                "news_category": item["category"],
                "video_id": None,
                "error": str(e),
                "duration_seconds": 12,
                "resolution": "1080x1920",
            })

    successful = sum(1 for r in results if r.get("video_id"))
    print(f"\nVideo generation complete: {successful}/{len(items_to_process)} successful.")

    return results
