
from core import identity as brand
import re
import html
import unicodedata


PRONUNCIATIONS = {
    "Git": "git",
    "GitHub": "Git Hub",
    "GitLab": "Git Lab",
    "CUDA": "Kooda",
    "YOLO": "Yolo",
    "SQL": "S Q L",
    "MySQL": "My S Q L",
    "PostgreSQL": "Postgres Q L",
    "NoSQL": "No S Q L",
    "FastAPI": "Fast A P I",
    "API": "A P I",
    "APIs": "A P I's",
    "REST": "Rest",
    "JSON": "Jason",
    "HTML": "H T M L",
    "CSS": "C S S",
    "JavaScript": "Java Script",
    "TypeScript": "Type Script",
    "Next.js": "Next J S",
    "Node.js": "Node J S",
    "ReactJS": "React J S",
    "ExpressJS": "Express J S",
    "NestJS": "Nest J S",
    "VS Code": "V S Code",
    "VSCode": "V S Code",
    "CPU": "C P U",
    "GPU": "G P U",
    "RAM": "Ram",
    "SSD": "S S D",
    "HDD": "H D D",
    "USB": "U S B",
    "HTTP": "H T T P",
    "HTTPS": "H T T P S",
    "URL": "U R L",
    "UI": "U I",
    "UX": "U X",
    "LLM": "L L M",
    "LLMs": "L L M's",
    "RAG": "Rag",
    "MCP": "M C P",
    "ADAS": "A Das",
    "NLU": "N L U",
    "NLP": "N L P",
    "ML": "M L",
    "AI": "A I",
    "PyTorch": "Pie Torch",
    "NumPy": "Num Pie",
    "OpenCV": "Open C V",
    "Uvicorn": "You vee corn",
    "Groq": "Grock",
    "HuggingFace": "Hugging Face",
    "FloodWatch": "Flood Watch",
    "VisionDrive": "Vision Drive",
    brand.DISPLAY: brand.NAME.title(),
    brand.NAME: brand.NAME.title(),
    "Arjo": "Arjo",
    "IIT": "I I T",
    "IITs": "I I T's",
    "B.Tech": "B Tech",
    "M.Tech": "M Tech",
    "C++": "C plus plus",
    "C#": "C sharp",
    "GB": "gigabytes",
    "MB": "megabytes",
    "KB": "kilobytes",
    "GHz": "gigahertz",
    "MHz": "megahertz",
    "ms": "milliseconds",
    "km": "kilometers"
}


def remove_markdown(text):

    # Remove fenced code blocks.
    text = re.sub(
        r"```[\s\S]*?```",
        " Code is available on the dashboard. ",
        text
    )

    # Convert Markdown links to their readable labels.
    text = re.sub(
        r"\[([^\]]+)\]\([^)]+\)",
        r"\1",
        text
    )

    # Remove inline code formatting.
    text = re.sub(
        r"`([^`]+)`",
        r"\1",
        text
    )

    # Remove Markdown headings.
    text = re.sub(
        r"(?m)^\s*#{1,6}\s+",
        "",
        text
    )

    # Remove bullet markers.
    text = re.sub(
        r"(?m)^\s*[-*+]\s+",
        "",
        text
    )

    # Remove horizontal separators.
    text = re.sub(
        r"(?m)^\s*[-*_]{3,}\s*$",
        "",
        text
    )

    # Remove emphasis and remaining backticks.
    text = text.replace("*", "")
    text = text.replace("`", "")
    text = text.replace("~~", "")

    text = re.sub(
        r"(?<!\w)_{1,2}(.+?)_{1,2}(?!\w)",
        r"\1",
        text
    )

    return text


def normalize_symbols(text):

    replacements = {
        "\u2011": "-",
        "\u2013": ", ",
        "\u2014": ", ",
        "\u2212": " minus ",
        "\u2192": " to ",
        "\u2190": " from ",
        "\u2265": " greater than or equal to ",
        "\u2264": " less than or equal to ",
        "\u00d7": " times ",
        "\u00f7": " divided by ",
        "\u00b0C": " degrees Celsius",
        "\u00b0F": " degrees Fahrenheit",
        "\u00b0": " degrees",
        "%": " percent",
        "\u2713": "",
        "\u2714": "",
        "\u274c": "",
        "|": ", "
    }

    for symbol, replacement in replacements.items():

        text = text.replace(
            symbol,
            replacement
        )

    return text


def apply_pronunciations(text):

    terms = sorted(
        PRONUNCIATIONS,
        key=len,
        reverse=True
    )

    lookup = {
        term.casefold(): value
        for term, value in PRONUNCIATIONS.items()
    }

    pattern = (
        r"(?<!\w)(?:"
        + "|".join(re.escape(term) for term in terms)
        + r")(?!\w)"
    )

    return re.sub(
        pattern,
        lambda match: lookup[match.group().casefold()],
        text,
        flags=re.IGNORECASE
    )


def format_for_speech(text):

    if not text:
        return ""

    text = str(text)

    text = html.unescape(text)

    text = unicodedata.normalize(
        "NFKC",
        text
    )

    text = remove_markdown(text)
    # Remove trailing source sections from spoken output.
# The original response remains visible in the HUD.

    text = re.split(
        r"(?im)^\s*(?:#{1,6}\s*)?"
        r"\**(?:sources|references|source links)"
        r"\**\s*:?\s*$",
        text,
        maxsplit=1
    )[0]

    # Avoid reading long website addresses aloud.
    text = re.sub(
        r"https?://[^\s]+",
        "the website",
        text
    )

    text = normalize_symbols(text)

    text = apply_pronunciations(text)

    # Remove common emoji ranges.
    text = re.sub(
        r"[\U0001F300-\U0001FAFF]",
        "",
        text
    )

    text = re.sub(
        r"[\uFE0F\u200D]",
        "",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()
