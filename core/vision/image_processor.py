from io import BytesIO
from .privacy_controller import CFG


def resize(image, crop=None):
    from PIL import Image
    cfg = CFG["screen_capture"]
    out = image.crop(crop) if crop else image.copy()
    out.thumbnail((min(2560,cfg["maximum_width"]),min(1440,cfg["maximum_height"])),
                  Image.Resampling.LANCZOS)
    return out


def prepare(image, threshold=False, denoise=False):
    import numpy as np, cv2
    from PIL import Image
    gray = cv2.cvtColor(np.asarray(image),cv2.COLOR_RGB2GRAY)
    if gray.mean()<125:
        gray = 255-gray
    if denoise:
        gray = cv2.medianBlur(gray,3)
    gray = cv2.normalize(gray,None,0,255,cv2.NORM_MINMAX)
    if threshold:
        gray = cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                     cv2.THRESH_BINARY,31,10)
    return Image.fromarray(gray)


def encode(image, fmt="JPEG"):
    stream = BytesIO()
    image.save(stream,fmt,quality=CFG["screen_capture"]["jpeg_quality"])
    return stream.getvalue()
