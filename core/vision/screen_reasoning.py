from . import application_analyzer, screen_summarizer, code_inspector, code_analyzer
from . import chart_analyzer, document_analyzer, error_analyzer
from .intent_classifier import classify


def analyze(ctx,question):
    mode = classify(question)
    a = application_analyzer.analyze(ctx)
    items = a["visible_items"]
    activity = items.get("page_type")
    inferred = (["You may be reviewing "+activity+"."] if activity else
                ["You may be editing "+items["language"]+" code."] if items.get("language") else [])
    limitations = [ctx.warnings] if ctx.warnings else []
    if (ctx.ocr.get("confidence") or 0)<70:
        limitations.append("OCR confidence is low or unavailable.")
    if not ctx.controls:
        limitations.append("No accessible controls were identified.")
    if mode=="BROWSER_TAB_INSPECTION" and not items["tabs"]:
        limitations.append("I couldn't verify the visible tabs.")
    if mode=="EDITOR_CONTEXT" and not items.get("active_file"):
        limitations.append("I couldn't confirm the active file.")
    if mode=="BROWSER_CONTEXT" and not items.get("website"):
        limitations.append("I couldn't verify the site from a visible address.")
    a.update(analysis_mode=mode,inferences=inferred,limitations=limitations,findings=[],
             confidence=ctx.ocr.get("confidence"),recommended_action="Refresh if the view changes.")
    ctx.analysis = a
    text = a["observed_content"]
    a["summary"] = screen_summarizer.summarize(a,ctx)
    if mode=="BROWSER_TAB_INSPECTION":
        if items["tabs"]:
            return "The visible tabs are "+", ".join(items["tabs"][:8])+". Other tabs may be hidden."
        return "I couldn't verify the visible tabs. Try showing the browser tab strip."
    if mode=="EDITOR_CONTEXT" and "which file am i" in question.lower():
        if items.get("active_file"):
            return "The editor title identifies "+items["active_file"]+" as the active file."
        return "I can't confirm which file is active from this window."
    if mode=="CONTEXTUAL_FOLLOWUP":
        a["recommended_action"] = ("Ask me to diagnose the visible error." if a["detected_errors"] else
                                   "Ask about a specific visible item for more detail.")
    if mode=="OCR_READING":
        return text[:1600] or "No readable text."
    if mode=="CODE_EXPLANATION":
        return code_analyzer.describe(text)
    if mode in ("CHART_ANALYSIS","DIAGRAM_ANALYSIS"):
        return chart_analyzer.describe(text)
    if mode=="DOCUMENT_SUMMARY":
        return document_analyzer.summarize(text)
    if mode in ("CODE_INSPECTION","ERROR_DIAGNOSIS"):
        a["findings"] = code_inspector.inspect(ctx)
        a["recommended_action"] = "Verify the finding before requesting an engineering plan."
        explanation = error_analyzer.explain(text) if mode=="ERROR_DIAGNOSIS" or a["detected_errors"] else ""
        basis = a.get("source","")
        if basis=="Visible OCR only":
            basis = "I could only check visible text, which may be incomplete."
        file = items.get("active_file")
        intro = f"Active file {file} ({items.get('language') or 'language unknown'})." if file else ""
        return " ".join([intro,explanation,basis,*a["findings"][:5]]).strip()
    return " ".join([a["summary"],*limitations[:2]])
