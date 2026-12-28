"""Exact voice phrases also form the allowlist for capture requests."""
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
    "explain this error":"ERROR_DIAGNOSIS","diagnose this terminal error":"ERROR_DIAGNOSIS",
    "what's causing that error":"ERROR_DIAGNOSIS","check this code for errors":"CODE_INSPECTION",
    "review the code on my screen":"CODE_INSPECTION","what files are open":"EDITOR_CONTEXT",
    "summarize this web page":"WEBPAGE_SUMMARY","read the screen":"OCR_READING",
    "what is on my monitor":"GENERAL_SUMMARY","inspect my screen":"GENERAL_SUMMARY",
})


def normalize(text):
    return re.sub(r"^(?:hey )?jarvis[,\s]+", "", " ".join(text.lower().split())).rstrip(".?!")


def classify(text):
    return MODES.get(normalize(text), "GENERAL_SUMMARY")
