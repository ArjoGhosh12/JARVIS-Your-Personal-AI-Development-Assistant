
from core import identity as brand
import re


CORRECTIONS = {

    "vs code": [
        "v s code",
        "visual studio code",
        "vee ess code"
    ],

    "github": [
        "git hub",
        "get hub"
    ],

    "chatgpt": [
        "chat gpt",
        "chat g p t"
    ],

    "fastapi": [
        "fast api",
        "fast a p i"
    ],

    "powershell": [
        "power shell"
    ],

    "floodwatch": [
        "flood watch"
    ],

    "visiondrive": [
        "vision drive"
    ],

    "mongodb": [
        "mongo db",
        "mongo d b"
    ],

    "nodejs": [
        "node js",
        "node j s"
    ],

    brand.NAME.lower(): [brand.DISPLAY, "o r i o n"],

}


def normalize_text(text):

    text = text.strip()

    for correct_word, variations in CORRECTIONS.items():

        for variation in variations:

            pattern = (
                r"\b"
                + re.escape(variation)
                + r"\b"
            )

            text = re.sub(
                pattern,
                correct_word,
                text,
                flags=re.IGNORECASE
            )

    return text


if __name__ == "__main__":

    examples = [

        "Open visual studio code",

        "Start the fast api server",

        "Open my flood watch project",

        "Search git hub for Python projects"

    ]

    for example in examples:

        print("Original :", example)
        print("Corrected:", normalize_text(example))
        print()
