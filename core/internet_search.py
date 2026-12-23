
from ddgs import DDGS
from urllib.parse import urlparse
import re


MAX_RESULTS = 5
MAX_SNIPPET_LENGTH = 450


def clean_text(text):

    text = str(text or "")

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


def valid_url(url):

    try:

        parsed = urlparse(url)

        return (
            parsed.scheme in {"http", "https"}
            and bool(parsed.netloc)
        )

    except ValueError:

        return False



def search_internet(query):

    query = clean_text(query)[:500]

    if not query:

        return {
            "success": False,
            "error": "Search query is empty."
        }

    backends = [
        "auto",
        "google",
        "bing",
        "duckduckgo",
        "brave"
    ]

    errors = []

    for backend in backends:

        try:

            print(
                f"[INTERNET] Searching: {query} "
                f"| Backend: {backend}",
                flush=True
            )

            raw_results = DDGS(timeout=5).text(
                query,
                max_results=MAX_RESULTS,
                backend=backend
            )

            results = []
            seen = set()

            for item in raw_results:

                url = item.get("href", "")

                if not valid_url(url) or url in seen:
                    continue

                seen.add(url)

                results.append({
                    "title": clean_text(
                        item.get("title")
                    )[:200],

                    "snippet": clean_text(
                        item.get("body")
                    )[:MAX_SNIPPET_LENGTH],

                    "url": url,

                    "domain": urlparse(url).netloc
                })

            if not results:

                errors.append(
                    f"{backend}: Empty results"
                )

                continue

            print(
                f"[INTERNET] Success using {backend}. "
                f"Found {len(results)} results.",
                flush=True
            )

            return {
                "success": True,
                "query": query,
                "backend": backend,
                "total_results": len(results),
                "results": results
            }

        except Exception as error:

            errors.append(
                f"{backend}: {error}"
            )

            print(
                f"[INTERNET] {backend} failed: {error}",
                flush=True
            )

    return {
        "success": False,
        "query": query,
        "error": "All search backends failed.",
        "details": errors
    }

def search_news(topic):

    topic = clean_text(topic)[:500]

    if not topic:
        topic = "latest news"

    try:

        print(
            f"[NEWS] Searching: {topic}",
            flush=True
        )

        raw_results = DDGS(timeout=10).news(
            topic,
            max_results=MAX_RESULTS,
            timelimit="w"
        )

        results = []
        seen = set()

        for item in raw_results:

            url = item.get("url", "")

            if not valid_url(url) or url in seen:
                continue

            seen.add(url)

            results.append({
                "title": clean_text(
                    item.get("title")
                )[:200],

                "description": clean_text(
                    item.get("body")
                )[:MAX_SNIPPET_LENGTH],

                "source": clean_text(
                    item.get("source")
                ),

                "published": str(
                    item.get("date", "")
                ),

                "url": url
            })

        return {
            "success": bool(results),
            "topic": topic,
            "total_results": len(results),
            "results": results
        }

    except Exception as error:

        print(
            f"[NEWS ERROR] {error}",
            flush=True
        )

        return {
            "success": False,
            "error": str(error)
        }
