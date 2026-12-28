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
    small = size <= 24
    for r in range(125,0,-1):
        light = (1-r/125)**2
        draw.ellipse(box(128-r,128-r,128+r,128+r),
                     fill=(8, int(14+60*light), int(40+90*light)))
    # A continuous blue-to-aqua orbit with a north-east guiding star.
    margin = 12 if small else 15
    width = 23 if small else 16
    for angle in range(-28, 300):
        t = (angle+28)/328
        color = tuple(round(a+(b-a)*t) for a,b in
                      zip((126,91,255),(47,255,245)))
        draw.arc(box(margin,margin,256-margin,256-margin),
                 angle,angle+2,fill=color,width=scale*width)
    signal = Image.new("RGBA", image.size)
    brush = ImageDraw.Draw(signal)
    heights = (31,59,31) if small else (18,40,62,40,18)
    radius, step = (12,38) if small else (9,29)
    for i,h in enumerate(heights):
        x = 128 + (i-len(heights)//2)*step
        brush.rounded_rectangle(box(x-radius,128-h,x+radius,128+h),
                                radius=radius*scale,fill="#f2ffff" if h>50 else "#52edff")
    if small:
        brush.ellipse(box(185,39,217,71),fill="white")
    else:
        brush.polygon([box(x,y) for x,y in ((202,19),(210,46),(235,54),(210,62),
                                            (202,89),(194,62),(169,54),(194,46))],
                      fill="white")
    if not small:
        image.alpha_composite(signal.filter(ImageFilter.GaussianBlur(8*scale)))
    image.alpha_composite(signal)
    return image.resize((size,size),Image.Resampling.LANCZOS)


if __name__=="__main__":
    ICO = [render(size) for size in SIZES]
    ICO[-1].save(ICON,format="ICO",sizes=[i.size for i in ICO],append_images=ICO[:-1])
