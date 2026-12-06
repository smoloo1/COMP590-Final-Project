import argparse, sys
p = argparse.ArgumentParser(description="Resize an image to a target width.")
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
p.add_argument("--width", type=int, required=True)
a = p.parse_args()
try:
    from PIL import Image
except ImportError:
    sys.exit("Pillow is not installed")
img = Image.open(a.input)
h = round(img.height * a.width / img.width)
img.resize((a.width, h)).save(a.output)
print(f"wrote {a.output} ({a.width}x{h})")
