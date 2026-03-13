"""
Stage 1: Fetch trending AI news/tools using OpenAI with web search.
Returns structured data with title, summary, image URL for each item.
"""

import json
from openai import OpenAI


def fetch_ai_news(client: OpenAI, max_retries: int = 3) -> list[dict]:
    """Fetch top 3 trending AI news/tools using OpenAI web search."""

    for attempt in range(max_retries):
        try:
            return _fetch(client)
        except (json.JSONDecodeError, ValueError) as e:
            print(f"  Attempt {attempt + 1} failed: {e}")
            if attempt == max_retries - 1:
                raise
    return []


def _fetch(client: OpenAI) -> list[dict]:
    response = client.responses.create(
        model="gpt-5.2",
        tools=[{"type": "web_search_preview"}],
        input=(
            "Search the web for the top 3 trending AI news stories or AI tools "
            "from the last 24-48 hours. For each item, provide:\n"
            "1. title - a short headline\n"
            "2. summary - 2-3 sentence description of the news or tool\n"
            "3. image_url - a real, publicly accessible image URL related to the news/tool "
            "(official logo, screenshot, or product image)\n"
            "4. category - either 'news' or 'tool'\n"
            "5. source - where the news is from\n\n"
            "Return ONLY a valid JSON array with exactly 3 objects. No markdown, no explanation. "
            "Example format:\n"
            '[{"title":"...","summary":"...","image_url":"...","category":"news","source":"..."}]'
        ),
    )

    raw_text = response.output_text.strip()

    # Clean up markdown code fences if present
    if raw_text.startswith("```"):
        raw_text = raw_text.split("\n", 1)[1]
        if raw_text.endswith("```"):
            raw_text = raw_text[:-3].strip()

    news_items = json.loads(raw_text)

    if not isinstance(news_items, list) or len(news_items) != 3:
        raise ValueError(
            f"Expected 3 news items, got "
            f"{len(news_items) if isinstance(news_items, list) else 'non-list'}"
        )

    # Validate each item has required fields
    required = {"title", "summary", "image_url", "category", "source"}
    for i, item in enumerate(news_items):
        missing = required - set(item.keys())
        if missing:
            raise ValueError(f"News item {i} missing fields: {missing}")

    print(f"Fetched {len(news_items)} AI news items:")
    for i, item in enumerate(news_items):
        print(f"  {i+1}. [{item['category']}] {item['title']}")

    return news_items
