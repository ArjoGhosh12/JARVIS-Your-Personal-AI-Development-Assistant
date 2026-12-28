"""Normalize explicit requests before matching the capture allowlist."""
from core import identity as brand
import re

PHRASES = {
    "GENERAL_SUMMARY": "what is on my screen|summarize my screen|capture my monitor|summarize my monitor|capture primary monitor|summarize screen",
    "APPLICATION_IDENTIFICATION": "what application am i using|what app am i using|which application is active",
    "BROWSER_CONTEXT": "which website am i using|what website am i on|which site am i on",
    "BROWSER_TAB_INSPECTION": "which tabs are visible|which tabs are open|what tabs are open|show visible tabs",
    "WEBPAGE_SUMMARY": "summarize this webpage|summarize this page|summarize the visible webpage",
    "EDITOR_CONTEXT": "which files are open|which file am i working on|what file am i editing|what project am i working on",
    "FILE_EXPLORER_CONTEXT": "which folder is open|what folder am i in|which files are visible|summarize this folder",
    "OCR_READING": "read|read the text on my screen|read my screen",
    "CODE_EXPLANATION": "explain this code|explain the code on my screen|explain that function",
    "CODE_INSPECTION": "inspect this code|inspect that code|inspect code|review this code|inspect the code on my screen",
    "ERROR_DIAGNOSIS": "explain this terminal error|explain the error on my screen|diagnose errors|diagnose this error|inspect this error|what is causing that error|why is my application failing|what does that error mean|which line is causing the problem|how can i fix it",
    "DOCUMENT_SUMMARY": "summarize this document",
    "CHART_ANALYSIS": "explain this graph|analyze this chart|explain this chart",
    "DIAGRAM_ANALYSIS": "explain this diagram|analyze this diagram",
    "CONTEXTUAL_FOLLOWUP": "what should i do next|what about that",
}
MODES = {phrase: mode for mode, phrases in PHRASES.items() for phrase in phrases.split("|")}
MODES.update({
    "show me my screen":"GENERAL_SUMMARY", "can you see my screen":"GENERAL_SUMMARY", "see my screen":"GENERAL_SUMMARY",
    "what am i looking at":"GENERAL_SUMMARY","what do you see on my screen":"GENERAL_SUMMARY",
    "what is visible on my screen":"GENERAL_SUMMARY",
    "analyze my screen":"GENERAL_SUMMARY","capture my screen":"GENERAL_SUMMARY",
    "which application am i using":"APPLICATION_IDENTIFICATION","which app am i using":"APPLICATION_IDENTIFICATION",
    "what is on screen":"GENERAL_SUMMARY","whats on my screen":"GENERAL_SUMMARY",
    "what can you see on my screen":"GENERAL_SUMMARY","what is displayed on my screen":"GENERAL_SUMMARY",
    "take a look at my screen":"GENERAL_SUMMARY","describe what you see on my screen":"GENERAL_SUMMARY",
    "what files can you see":"FILE_EXPLORER_CONTEXT","which tabs can you see":"BROWSER_TAB_INSPECTION",
    "check the code on my screen for errors":"CODE_INSPECTION",
    "what website am i using":"BROWSER_CONTEXT","what site am i on":"BROWSER_CONTEXT",
    "what website am i on":"BROWSER_CONTEXT","what tabs are visible":"BROWSER_TAB_INSPECTION",
    "what files are visible":"FILE_EXPLORER_CONTEXT","analyze this document":"DOCUMENT_SUMMARY",
    "what is causing this error":"ERROR_DIAGNOSIS","what's causing this error":"ERROR_DIAGNOSIS",
    "check my code for errors":"CODE_INSPECTION","explain my code":"CODE_EXPLANATION",
    "inspect my code":"CODE_INSPECTION","refresh screen context":"GENERAL_SUMMARY",
    "explain this error":"ERROR_DIAGNOSIS","diagnose this terminal error":"ERROR_DIAGNOSIS",
    "what's causing that error":"ERROR_DIAGNOSIS","check this code for errors":"CODE_INSPECTION",
    "review the code on my screen":"CODE_INSPECTION","what files are open":"EDITOR_CONTEXT",
    "summarize this web page":"WEBPAGE_SUMMARY","read the screen":"OCR_READING",
    "what is on my monitor":"GENERAL_SUMMARY","inspect my screen":"GENERAL_SUMMARY",
})


def normalize(text):
    cmd = " ".join(text.casefold().replace("\u2019", "'").split()).rstrip(".?! ")
    cmd = re.sub(r"[,;:!?]+", " ", cmd)
    cmd = " ".join(cmd.split())
    cmd = re.sub(r"^(?:okay |ok |please )?(?:hey )?(?:orion|o r i o n)[. ]+", "", cmd)
    cmd = brand.strip_prefix(cmd)
    if cmd in ("what am i doing right now", "what am i doing at the moment",
               "what am i currently doing", "tell me what i am looking at",
               "tell me what i'm looking at"):
        return "what am i looking at"
    cmd = re.sub(r"\b(?:right now|at the moment|currently|as of now)\b", " ", cmd)
    cmd = " ".join(cmd.split())
    if cmd in MODES:
        return cmd
    cmd = re.sub(r"^(?:(?:please|can you|could you|would you|will you|are you able to|i want you to|i need you to|tell me(?= what| which| how))[ ,]+)+", "", cmd)
    cmd = re.sub(r"(?:,? (?:please|right now|currently|for me))+$", "", cmd)
    # Remove a request wrapper only before a complete question, never a negation.
    cmd = re.sub(r"^(?:check|see|find out) (?:for me )?(?=what\b|which\b)", "", cmd)
    if cmd in ("what i am looking at", "what i'm looking at"):
        return "what am i looking at"
    cmd = cmd.replace("summarise ", "summarize ").replace("analyse ", "analyze ")
    if cmd in MODES:
        return cmd
    cmd = re.sub(r"\b(?:this|the|my current) screen\b", "my screen", cmd)
    return cmd.replace("which website am i on","what website am i on")


def classify(text):
    return MODES.get(normalize(text), "GENERAL_SUMMARY")
