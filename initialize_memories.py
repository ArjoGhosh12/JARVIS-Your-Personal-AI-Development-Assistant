
from core import identity as brand
import json

from core.memory.memory_manager import (
    memory_manager
)

from core.memory.preference_manager import (
    preference_manager
)


MEMORIES = [

    {
        "content": (
            "Flash Flood Prediction System for Hilly Regions using Multi-Source Data Theme is a machine learning "
            "and geospatial intelligence platform "
            "for flash flood hazard assessment."
        ),
        "project": "FloodWatch",
        "importance": 0.90
    },

    {
        "content": (
            "VisionDrive is a YOLO-based "
            "driver assistance research project."
        ),
        "project": "VisionDrive",
        "importance": 0.90
    },

    {
        "content": (
            f"{brand.NAME} is a personal AI development "
            "assistant with voice interaction, "
            "desktop automation and codebase RAG."
        ),
        "project": "ORION",
        "importance": 0.95
    },

    {
        "content": (
            "First activate the orion Conda "
            "environment, then execute "
            f"start_island.bat to launch {brand.NAME}."
        ),
        "memory_type": "procedural",
        "project": "ORION",
        "importance": 0.90
    },

    {
        "content": (
            f"{brand.NAME} uses Faster Whisper for "
            "speech recognition and Edge TTS "
            "for speech synthesis."
        ),
        "project": "ORION",
        "importance": 0.85
    }
]


PREFERENCES = [

    ("preferred_editor", "VS Code", "development"),

    ("operating_system", "Windows 11", "system"),

    ("assistant_name", brand.NAME, "assistant"),

    ("preferred_browser", "Zen Browser", "software"),

    ("default_environment", "orion", "development"),

    ("response_style", "concise and technical", "assistant")
]


def main():

    print(f"INITIALIZING {brand.NAME} MEMORIES")

    for memory in MEMORIES:

        result = memory_manager.remember(
            **memory
        )

        print(
            json.dumps(
                result,
                indent=2
            )
        )

    for key, value, category in PREFERENCES:

        existing = (
            preference_manager.get_preference(key)
        )

        # Do not overwrite preferences that
        # the user has already configured.

        if existing["found"]:

            print(
                f"[SKIPPED] {key} already exists."
            )

            continue

        result = (
            preference_manager.set_preference(
                key,
                value,
                category
            )
        )

        print(
            json.dumps(
                result,
                indent=2
            )
        )

    print("\nMEMORY DATABASE STATISTICS")

    print(
        json.dumps(
            memory_manager.statistics(),
            indent=2
        )
    )


if __name__ == "__main__":

    main()
