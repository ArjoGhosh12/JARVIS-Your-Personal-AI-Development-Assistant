import subprocess
import re
import shutil
from statistics import mean, median
from .image_processor import encode, prepare
from .privacy_controller import CFG, SECRET, clean


def executable():
    return shutil.which(CFG["ocr"]["executable_path"] or "tesseract") or shutil.which("tesseract")


def parse(data, image):
    from PIL import ImageDraw
    draw = ImageDraw.Draw(image)
    lines = {}
    for row in data.splitlines()[1:12001]:
        cells = row.split("\t",11)
        if len(cells)!=12 or cells[0]!="5" or not cells[-1].strip():
            continue
        x,y,w,h = map(int,cells[6:10])
        lines.setdefault(tuple(cells[1:5]),[]).append(dict(
            text=cells[-1][:256],box=[x,y,w,h],confidence=float(cells[10])))
    words, result = [], []
    left = min((v[0]["box"][0] for v in lines.values()),default=0)
    pitch = max(4,median([w["box"][2]/len(w["text"]) for v in lines.values() for w in v] or [8]))
    remaining = min(12000,CFG["ocr"]["maximum_text_characters"])
    for group in lines.values():
        line, end = "", left
        for word in group:
            x,y,w,h = word["box"]
            line += " "*min(64,max(int(bool(line)),round((x-end)/pitch)))+word["text"]
            end = x+w
        if SECRET.search(line) or re.search(
                r"(?i)password|apikey|secret|authorization|bearer", "".join(line.split())):
            for word in group:
                x,y,w,h = word["box"]
                draw.rectangle((0,y-4,image.width,y+h+4),fill="black")
            line = "[redacted]"
        elif remaining>0:
            words.extend(group)
        if remaining>0:
            result.append(line[:remaining])
            remaining -= len(line)+1
    return dict(text=clean("\n".join(result)),words=words[:3000],
                confidence=round(mean(w["confidence"] for w in words),1) if words else None,
                uncertain=sum(w["confidence"]<70 for w in words))


def extract(image, code=False):
    cfg = CFG["ocr"]
    if not cfg["enabled"] or not executable():
        raise FileNotFoundError()
    source = prepare(image) if cfg["preprocessing_enabled"] else image
    data = subprocess.run([executable(),"stdin","stdout","-l",cfg["language"],
                           "--psm","6" if code else "3","tsv"],
                          input=encode(source,"PNG"),capture_output=True,check=True,
                          timeout=min(15,cfg["timeout_seconds"]),
                          creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    return parse(data.stdout[:2000000].decode("utf8","replace"),image)
