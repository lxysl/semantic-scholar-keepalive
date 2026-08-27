#!/usr/bin/env python3

import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


# 固定读取一篇长期存在的论文：
# Attention Is All You Need
PAPER_ID = "ARXIV:1706.03762"

API_URL = (
    "https://api.semanticscholar.org/graph/v1/paper/"
    + urllib.parse.quote(PAPER_ID, safe=":")
)

FIELDS = "paperId,title,year,url"

# “重试 5 次” = 首次请求失败后，最多再尝试 5 次。
# 因此总请求次数最多为 6 次。
MAX_RETRIES = 5

# 这些通常属于暂时性错误，适合重试。
RETRYABLE_HTTP_CODES = {
    429,  # Too Many Requests
    500,  # Internal Server Error
    502,  # Bad Gateway
    503,  # Service Unavailable
    504,  # Gateway Timeout
}


def get_retry_delay(
    retry_number: int,
    exc: urllib.error.HTTPError | None = None,
) -> float:
    """
    指数退避：
    第 1 次重试约 1 秒
    第 2 次重试约 2 秒
    第 3 次重试约 4 秒
    第 4 次重试约 8 秒
    第 5 次重试约 16 秒

    如果服务器返回 Retry-After，则优先遵守。
    """

    if exc is not None:
        retry_after = exc.headers.get("Retry-After")

        if retry_after:
            try:
                return min(float(retry_after), 60.0)
            except ValueError:
                pass

    base_delay = 2 ** (retry_number - 1)

    # 加一点随机抖动，避免多个定时任务同时重新请求。
    jitter = random.uniform(0, 0.5)

    return min(base_delay + jitter, 30.0)


def main() -> int:
    api_key = os.environ.get(
        "SEMANTIC_SCHOLAR_API_KEY",
        "",
    ).strip()

    if not api_key:
        print(
            "SEMANTIC_SCHOLAR_API_KEY is not set.",
            file=sys.stderr,
        )
        return 2

    params = urllib.parse.urlencode(
        {
            "fields": FIELDS,
        }
    )

    url = f"{API_URL}?{params}"

    headers = {
        "x-api-key": api_key,
        "User-Agent": "semantic-scholar-keepalive/1.0",
        "Accept": "application/json",
    }

    total_attempts = MAX_RETRIES + 1

    for attempt in range(1, total_attempts + 1):
        request = urllib.request.Request(
            url,
            headers=headers,
        )

        try:
            print(
                f"Semantic Scholar request "
                f"{attempt}/{total_attempts}..."
            )

            with urllib.request.urlopen(
                request,
                timeout=30,
            ) as response:
                body = response.read().decode("utf-8")
                payload = json.loads(body)

            paper_id = payload.get(
                "paperId",
                "Unknown paper ID",
            )
            title = payload.get(
                "title",
                "Unknown title",
            )
            year = payload.get(
                "year",
                "Unknown year",
            )
            paper_url = payload.get(
                "url",
                "No URL",
            )

            print(
                "Semantic Scholar keepalive request succeeded."
            )
            print(f"Paper ID: {paper_id}")
            print(f"Paper: {title}")
            print(f"Year: {year}")
            print(f"URL: {paper_url}")

            return 0

        except urllib.error.HTTPError as exc:
            body = exc.read().decode(
                "utf-8",
                errors="replace",
            )

            print(
                f"Semantic Scholar API returned "
                f"HTTP {exc.code}: {body}",
                file=sys.stderr,
            )

            # 401 / 403 通常不是临时故障，
            # 没必要继续指数退避重试。
            if exc.code in {401, 403}:
                print(
                    "Authentication failed. Check "
                    "SEMANTIC_SCHOLAR_API_KEY.",
                    file=sys.stderr,
                )
                return 1

            if exc.code not in RETRYABLE_HTTP_CODES:
                print(
                    "HTTP error is not retryable.",
                    file=sys.stderr,
                )
                return 1

            if attempt > MAX_RETRIES:
                print(
                    "Semantic Scholar API still failed "
                    f"after {MAX_RETRIES} retries.",
                    file=sys.stderr,
                )
                return 1

            delay = get_retry_delay(
                retry_number=attempt,
                exc=exc,
            )

            print(
                f"Temporary API error. "
                f"Retrying in {delay:.1f} seconds...",
                file=sys.stderr,
            )

            time.sleep(delay)

        except (
            urllib.error.URLError,
            TimeoutError,
        ) as exc:
            print(
                f"Network error: {exc}",
                file=sys.stderr,
            )

            if attempt > MAX_RETRIES:
                print(
                    "Could not reach Semantic Scholar "
                    f"after {MAX_RETRIES} retries.",
                    file=sys.stderr,
                )
                return 1

            delay = get_retry_delay(
                retry_number=attempt,
            )

            print(
                f"Retrying in {delay:.1f} seconds...",
                file=sys.stderr,
            )

            time.sleep(delay)

        except json.JSONDecodeError as exc:
            print(
                f"Semantic Scholar returned invalid JSON: {exc}",
                file=sys.stderr,
            )
            return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
