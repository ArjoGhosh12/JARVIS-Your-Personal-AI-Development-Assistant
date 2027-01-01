from core.workspace.technology_detector import LANG

TYPES = {ext:kind for kind, extensions in {
    "dataset":"csv parquet hdf5 h5 npy npz tsv jsonl",
    "model":"onnx pt pth safetensors gguf ckpt tflite",
    "photograph":"jpg jpeg heic cr2 nef dng",
    "image":"png webp gif bmp svg",
    "video":"mp4 mov avi mkv webm",
    "document":"pdf doc docx odt txt ppt pptx md rtf xlsx",
    "academic":"tex bib",
    "research":"ris nbib",
    "archive":"zip rar tar gz 7z bz2 xz",
    "script":"ps1 cmd bat sh bash",
    "configuration":"ini cfg yaml yml json toml xml",
    "artifact":"obj dll exe o pyc class pdb lib",
    "source":"ipynb html css sql h"
}.items() for ext in extensions.split()}


def classify(path, directory):
    if directory:
        return "directory", 1
    ext = path.suffix[1:].casefold()
    kind = "source" if ext in LANG else TYPES.get(ext,"file")
    return kind, .55 if kind in {"research","academic","photograph","dataset","model"} else .85

