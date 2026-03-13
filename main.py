"""
AI News Video Generator Pipeline
=================================
Fetches trending AI news via OpenAI web search, generates 15-second
news-style videos using Sora, and saves everything locally with cost tracking.
"""

import os
import sys
import time

from dotenv import load_dotenv
from openai import OpenAI

from src.fetch_news import fetch_ai_news
from src.generate_videos import generate_videos
from src.save_outputs import save_outputs


def main():
    load_dotenv()

    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key:
        print("ERROR: OPENAI_API_KEY not found in .env file.")
        sys.exit(1)

    client = OpenAI(api_key=openai_key)

    print("=" * 50)
    print("AI NEWS VIDEO GENERATOR")
    print("=" * 50)

    # Stage 1: Fetch news via OpenAI web search
    print("\n[STAGE 1/3] Fetching trending AI news (OpenAI)...")
    start = time.time()
    try:
        news_items = fetch_ai_news(client)
    except Exception as e:
        print(f"FATAL: Failed to fetch news: {e}")
        sys.exit(1)
    print(f"  Done in {time.time() - start:.1f}s")

    # Stage 2: Generate videos via Sora
    print("\n[STAGE 2/3] Generating videos with Sora...")
    start = time.time()
    video_results = generate_videos(client, news_items, max_videos=1)
    print(f"  Done in {time.time() - start:.1f}s")

    # Stage 3: Save outputs
    print("\n[STAGE 3/3] Saving videos and cost report...")
    output_dir = save_outputs(client, news_items, video_results)

    print(f"\nAll done! Output saved to: {output_dir}")


if __name__ == "__main__":
    main()
