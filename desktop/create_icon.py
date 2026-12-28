
from PIL import Image, ImageDraw

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

ASSETS = BASE_DIR / "assets"

ASSETS.mkdir(exist_ok=True)

SIZE = 256

image = Image.new(
    "RGBA",
    (SIZE, SIZE),
    (2, 8, 14, 255)
)

draw = ImageDraw.Draw(image)

cyan = (86, 230, 255, 255)

center = SIZE // 2

for radius, width in [

    (116, 3),
    (102, 7),
    (86, 2),
    (72, 6),
    (52, 3)

]:

    draw.ellipse(

        (
            center - radius,
            center - radius,
            center + radius,
            center + radius
        ),

        outline=cyan,

        width=width

    )

draw.ellipse(
    (94, 94, 162, 162),
    fill=(30, 150, 190, 255),
    outline=cyan,
    width=5
)

image.save(
    ASSETS / "orion_classic.ico",
    sizes=[
        (16, 16),
        (32, 32),
        (48, 48),
        (64, 64),
        (128, 128),
        (256, 256)
    ]
)

print("ORION icon created successfully.")
