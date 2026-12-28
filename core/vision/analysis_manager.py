import base64
import hashlib
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from . import window_detector, screen_capture, ocr_engine, ui_inspector, image_processor, code_analyzer
from .context_manager import Context
from .screen_context import ScreenContext
from .privacy_controller import CFG
from .vision_provider import Local, GroqVision, PROMPT
from .intent_classifier import classify
from .capture_diagnostics import reason, stage, initialize, VisionError


class Manager:
    def __init__(self):
        self.pool = ThreadPoolExecutor(1,thread_name_prefix="vision")
        self.context = Context()
        self.lock = self.context.lock
        self.external = GroqVision()
        self.state = "Ready"
        self.detail = ""
        self.job = self.offer = None
        self.last = -100

    def stop(self, clear=False):
        with self.lock:
            if self.job:
                self.job.set()
            self.offer = None
            self.detail = ""
            if clear:
                self.context.clear()
            self.state = "Context cleared" if clear else "Analysis cancelled"
            return self.state

    def preview(self):
        with self.lock:
            ctx = self.context.value
            dest = self.external.destination()
            if self.job or not ctx or not ctx.preview or not dest or ctx.warnings:
                raise PermissionError()
            token = secrets.token_urlsafe()
            fingerprint = hashlib.sha256(ctx.preview.encode()).digest()
            self.offer = (token,id(ctx),dest,time.monotonic()+30,fingerprint,PROMPT)
            self.state = "AWAITING DISCLOSURE APPROVAL"
            return dict(token=token,destination=dest,prompt=PROMPT,image=ctx.preview)

    def start(self, action, question="", scope=None, delay=0, token="", agent=None):
        with self.lock:
            if action not in ("capture","refresh","ocr","follow","analyze","revisit","plan","verify","approve"):
                raise PermissionError("Explicit screen request required")
            now = time.monotonic()
            if self.job or now-self.last<1:
                raise RuntimeError("Busy")
            ctx = self.context.value
            if action=="approve":
                offer,self.offer = self.offer,None
                if (not offer or not ctx or not secrets.compare_digest(token.encode(),offer[0].encode())
                        or offer[1]!=id(ctx) or offer[2]!=self.external.destination() or now>=offer[3]
                        or offer[4:]!=(hashlib.sha256(ctx.preview.encode()).digest(),PROMPT)):
                    raise PermissionError()
            self.offer = None
            self.last = now
            self.job = threading.Event()
            self.detail = ""
            self.state = "IDENTIFYING APPLICATION"
            return self.pool.submit(self.run,self.job,action,question,scope,delay,agent)

    def run(self,job,action,question,scope,delay,agent):
        start = time.monotonic()
        limit = min(45,CFG["performance"]["analysis_timeout_seconds"])
        def check(state=None):
            with self.lock:
                if job.is_set():
                    raise InterruptedError()
                if time.monotonic()-start>limit:
                    raise TimeoutError()
                if state:
                    self.state = state
        try:
            job.wait(delay)
            check()
            ctx = self.context.value
            if action=="verify":
                self.external.verify()
                check("ANALYSIS COMPLETE")
                return "Image input verified."
            if action in ("follow","analyze","approve"):
                if not ctx:
                    return self.finish(job,"Please request a fresh screen capture.")
                if action=="follow":
                    current = window_detector.active()
                    if current!=ctx.window:
                        self.context.clear()
                        return self.finish(job,"Application changed. Request a fresh capture.")
                check("SUMMARIZING SCREEN")
                if action=="approve" and self.context.value is not ctx:
                    raise PermissionError()
                result = (self.external.answer(ctx,PROMPT) if action=="approve"
                          else Local.answer(ctx,question))
                with self.lock:
                    check()
                    if self.context.value is not ctx:
                        return self.finish(job,"Capture expired.")
                    ctx.previous,ctx.result,ctx.question = ctx.result,result,question
                    return self.finish(job,result)
            previous = ctx if action in ("revisit","plan") else None
            if action in ("revisit","plan") and not previous:
                return self.finish(job,"Please request a fresh screen capture.")
            if not previous:
                self.context.clear()
            initialize()
            with stage("FOREGROUND_WINDOW_DETECTION"):
                window = window_detector.active()
            if previous and (previous.window!=window or previous.scope["mode"]!="active_window"):
                self.context.clear()
                return self.finish(job,"Application or document changed. Please select it and capture again.")
            self.context.clear()
            ctx = None
            scope = scope or dict(mode="active_window")
            controls,warnings = [],[]
            if scope["mode"]=="active_window":
                try:
                    with stage("UI_AUTOMATION"):
                        controls = ui_inspector.inspect(window["hwnd"])
                except (PermissionError, VisionError):
                    raise
                except Exception as exc:
                    import subprocess
                    if isinstance(exc, subprocess.TimeoutExpired):
                        raise VisionError("UI Automation timed out checking sensitive controls.") from exc
                    raise VisionError("UI Automation could not verify sensitive controls.") from exc
            check("CAPTURING WINDOW")
            with stage("SCREEN_CAPTURE"):
                frame = screen_capture.capture(window,cancel=job,**scope)
            check("READING SCREEN")
            image = image_processor.resize(frame)
            del frame
            stamp = time.time()
            try:
                with stage("OCR_EXTRACTION"):
                    ocr = ocr_engine.extract(image,window["category"] in ("terminal","editor"))
            except Exception:
                warnings.append("OCR unavailable or timed out. Preview withheld.")
                ocr = dict(text="",words=[],confidence=None,uncertain=0)
            check({"CODE_INSPECTION":"INSPECTING CODE","ERROR_DIAGNOSIS":"DIAGNOSING ERROR"}
                  .get(classify(question),"SUMMARIZING SCREEN"))
            jpeg = image_processor.encode(image) if ocr["words"] and CFG["dashboard"]["show_capture_preview"] else b""
            if len(jpeg)>min(2000000,CFG["vision_model"]["maximum_image_size_bytes"]):
                jpeg = b""
                warnings.append("Preview too large.")
            if scope["mode"]!="active_window":
                window = dict(window, project=None,title="")
            ctx = ScreenContext(window,scope,ocr,controls,base64.b64encode(jpeg).decode(),
                                question=question,warnings=" ".join(warnings),timestamp=stamp)
            with stage("SCREEN_SUMMARIZATION"):
                ctx.result = Local.answer(ctx,question)
            if previous:
                ctx.analysis["previous_mode"] = previous.analysis.get("analysis_mode")
                if classify(question)=="CONTEXTUAL_FOLLOWUP":
                    ctx.result += " "+ctx.analysis["recommended_action"]
            if action=="plan":
                from .error_analyzer import evidence
                check()
                if (not agent or window_detector.active()!=window
                        or evidence(previous.ocr["text"])[:2]!=evidence(ocr["text"])[:2]
                        or time.time()-previous.timestamp>CFG["screen_context"]["maximum_context_age_seconds"]):
                    ctx.result = "I cannot confirm the same issue. Diagnose the current error first."
                else:
                    ctx.result = code_analyzer.plan(ctx,agent)
            ctx.latency_ms = round((time.monotonic()-start-delay)*1000)
            with self.lock:
                check()
                self.context.put(ctx)
                return self.finish(job,ctx.result if ctx.warnings in ctx.result else ctx.result+" "+ctx.warnings)
        except InterruptedError:
            return "Analysis cancelled."
        except Exception as exc:
            state = "CAPTURE BLOCKED" if isinstance(exc,PermissionError) else "VISION ERROR"
            return self.failure(job,state,reason(exc,self.state))
        finally:
            with self.lock:
                self.job = None

    def failure(self,job,state,message):
        with self.lock:
            if not job.is_set():
                self.state = state
                self.detail = message
            return self.state+". "+message

    def finish(self,job,result):
        with self.lock:
            if job.is_set():
                return "Analysis cancelled."
            self.state = "ANALYSIS COMPLETE"
            return result
