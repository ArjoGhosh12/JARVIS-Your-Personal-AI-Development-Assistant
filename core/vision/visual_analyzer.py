"""Compatibility entry points for the local analysis pipeline."""
from .screen_reasoning import analyze


def overview(ctx):
    return analyze(ctx,"What is on my screen?")
