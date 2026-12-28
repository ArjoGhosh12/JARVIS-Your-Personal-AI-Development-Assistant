"""Rebuild the Windows icon from orbital geometry. Run as a module."""
from PIL import Image, ImageDraw, ImageFilter
from core.identity import ICON

SIZES = (16,20,24,32,40,48,64,96,128,256)


def render(size):
    scale = 4
    image = Image.new("RGBA",(256*scale,)*2)
    def box(*coords):
        return tuple(int(scale*c) for c in coords)
    draw = ImageDraw.Draw(image)
    draw.ellipse(box(7,7,249,249),fill="#031321",outline="#167491",width=scale*5)
    for r in range(107,0,-1):
        light = (1-r/107)**2
        draw.ellipse(box(128-r,128-r,128+r,128+r),
                     fill=(4,int(31+115*light),int(50+155*light),255))
    for start in (8,188):
        draw.arc(box(27,27,229,229),start,start+143,fill="#27d8fa",width=scale*10)
    orbit = Image.new("RGBA",image.size)
    brush = ImageDraw.Draw(orbit)
    brush.ellipse(box(0,79,256,177),outline="#70f4ff",width=scale*(9 if size<=32 else 5))
    brush.ellipse(box(218,91,238,111),fill="white")
    image.alpha_composite(orbit.rotate(34,resample=Image.Resampling.BICUBIC))
    ring = Image.new("RGBA",image.size)
    draw = ImageDraw.Draw(ring)
    draw.ellipse(box(66,66,190,190),fill="#05192c",outline="#beffff",width=scale*16)
    draw.ellipse(box(101,101,155,155),fill="#3fe3ff")
    draw.ellipse(box(114,114,142,142),fill="white")
    image.alpha_composite(ring.filter(ImageFilter.GaussianBlur(10*scale)))
    image.alpha_composite(ring)
    return image.resize((size,size),Image.Resampling.LANCZOS)


if __name__=="__main__":
    ICO = [render(size) for size in SIZES]
    ICO[-1].save(ICON,format="ICO",sizes=[i.size for i in ICO],append_images=ICO[:-1])
