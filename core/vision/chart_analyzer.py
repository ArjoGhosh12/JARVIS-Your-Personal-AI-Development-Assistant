def describe(text):
    labels = " / ".join(line.strip()[:70] for line in text.splitlines() if line.strip())[:400]
    return ("Possible visible labels: "+(labels or "none")+
            ". OCR cannot establish axes, values, trends or diagram relationships. "
            "Visual interpretation requires an approved image-capable model.")
