
from ddgs import DDGS
import time

BACKENDS = [
    "auto",
    "google",
    "bing",
    "duckduckgo",
    "brave",
    "yahoo",
    "mojeek"
]

QUERY = "Python latest stable release"

for backend in BACKENDS:

    print(f"\nTesting backend: {backend}")

    try:

        results = list(
            DDGS(timeout=10).text(
                QUERY,
                max_results=3,
                backend=backend
            )
        )

        if results:

            print(f"[SUCCESS] {len(results)} results")

            for result in results:
                print(result.get("title"))
                print(result.get("href"))

        else:
            print("[FAILED] Empty results")

    except Exception as error:

        print(f"[FAILED] {error}")

    time.sleep(2)
