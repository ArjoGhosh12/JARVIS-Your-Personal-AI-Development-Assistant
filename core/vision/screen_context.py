from dataclasses import dataclass,field
import time


@dataclass
class ScreenContext:
    window: dict
    scope: dict
    ocr: dict
    controls: list
    preview: str = field(repr=False)
    question: str = ""
    result: str = ""
    previous: str = ""
    warnings: str = ""
    latency_ms: int = 0
    timestamp: float = field(default_factory=time.time)
    analysis: dict = field(default_factory=dict)
