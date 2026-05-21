#!/usr/bin/env python3
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


API_URL = "https://api.semanticscholar.org/graph/v1/paper/search"


def main() -> int:
    api_key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY", "").strip()
    if not api_key:
        print("SEMANTIC_SCHOLAR_API_KEY is not set.", file=sys.stderr)
        return 2

    params = urllib.parse.urlencode(
        {
            "query": "machine learning",
            "limit": 1,
            "fields": "paperId,title,year,url",
        }
    )
    request = urllib.request.Request(
        f"{API_URL}?{params}",
        headers={
            "x-api-key": api_key,
            "User-Agent": "semantic-scholar-keepalive/1.0",
            "Accept": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"Semantic Scholar API returned HTTP {exc.code}: {body}", file=sys.stderr)
        if exc.code == 403:
            print(
                "Check that the GitHub secret contains a valid Semantic Scholar API key "
                "with no extra quotes, label text, or expired/revoked value.",
                file=sys.stderr,
            )
        return 1
    except urllib.error.URLError as exc:
        print(f"Could not reach Semantic Scholar API: {exc.reason}", file=sys.stderr)
        return 1

    papers = payload.get("data") or []
    if not papers:
        print("Semantic Scholar API returned no papers.", file=sys.stderr)
        return 1

    paper = papers[0]
    print("Semantic Scholar keepalive request succeeded.")
    print(f"Paper: {paper.get('title', 'Unknown title')}")
    print(f"Year: {paper.get('year', 'Unknown year')}")
    print(f"URL: {paper.get('url', 'No URL')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
