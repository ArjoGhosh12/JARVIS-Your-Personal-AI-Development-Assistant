
import re
from core.identity import strip_prefix

from core.internet_search import search_news


def handle_research_command(text):

    command = strip_prefix(text).rstrip(".!?")

    command = " ".join(command.split())

    normalized = command.casefold()

    general_news = {
        "news",
        "latest news",
        "today's news",
        "today's headlines",
        "tell me the news",
        "give me the latest news",
        "what is the latest news",
        "what are today's headlines"
    }

    topic = None

    if normalized in general_news:

        topic = "India world latest news"

    else:

        patterns = [

            r"(?:tell|give|show) me "
            r"(?:the )?latest news "
            r"(?:about|on|regarding) (.+)",

            r"latest news (?:about|on) (.+)",

            r"what is the latest news "
            r"(?:about|on) (.+)",

            r"(?:give|tell|show) me "
            r"(?:the )?latest (.+) news"
        ]

        for pattern in patterns:

            match = re.fullmatch(
                pattern,
                command,
                flags=re.IGNORECASE
            )

            if match:

                topic = match.group(1).strip()

                break

    if topic is None:
        return None

    print(
        f"[LOCAL NEWS] Topic: {topic}",
        flush=True
    )

    result = search_news(topic)

    if not result.get("success"):

        return (
            "I could not retrieve recent news "
            "at the moment, sir."
        )

    articles = result.get("results", [])[:3]

    if not articles:

        return (
            "I could not find any relevant "
            "news articles, sir."
        )

    headlines = []

    for index, article in enumerate(articles, 1):

        title = article["title"]

        source = article.get("source", "")

        headline = f"{index}. {title}."

        if source:

            headline += f" Reported by {source}."

        headlines.append(headline)

    return (
        f"Here are the latest available headlines "
        f"about {topic}, sir. "
        + " ".join(headlines)
    )
