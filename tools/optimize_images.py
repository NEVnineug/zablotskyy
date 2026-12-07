"""Convert the original clinic photos into responsive WebP sets.

Usage:  python3 tools/optimize_images.py <dir-with-originals>

The originals were downloaded from zablotskyy.ua (their Drupal /sites/default/files
and /themes/clinic/img folders). Each entry below maps an original file to a
short, descriptive name and a list of output widths. Output goes to
src/static/img/<name>-<width>.webp (and <name>.webp for single-size assets).
"""
import os
import sys
from collections import deque

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "src", "static", "img")

PHOTO = [640, 1024, 1600]
WIDE = [640, 1024, 1600, 2200]

# original file -> (name, widths, crop box as fractions (l, t, r, b) or None)
IMAGES = {
    # Дитячий центр
    "sites_default_files_2023-12_2-1.jpg": ("kids-room", PHOTO, None),
    "sites_default_files_2023-12_2-1_0.jpg": ("kids-cabinet", PHOTO, None),
    "themes_clinic_img_banner-2-new.webp": ("kid-smile", [640, 956], None),
    "sites_default_files_2017-10_1-1.jpg": ("kids-zone-lviv", PHOTO, None),
    "sites_default_files_2017-10_child2-1.jpg": ("kids-cabinet-lviv", PHOTO, None),
    "sites_default_files_2023-12_h7.jpg": ("kids-wall", PHOTO, None),
    # Засновник
    "themes_clinic_img_aboutZab_new.webp": ("prof-portrait", [480, 800, 1200], (0.0, 0.0, 1.0, 0.82)),
    "themes_clinic_img_zablotsky_portrait.webp": ("prof-round", [395], None),
    # Інтер'єри
    "sites_default_files_2023-11_f062fb5f-2d96-443d-aefb-710aae3eb00f.jpeg": ("reception-kyiv", WIDE, None),
    "sites_default_files_2023-12_9d0a5054-hdr.jpg": ("lounge-kyiv", WIDE, None),
    "sites_default_files_2023-12_5_1.jpg": ("corridor-kyiv", PHOTO, None),
    "sites_default_files_2023-12_c3.jpg": ("surgery-room", PHOTO, None),
    "sites_default_files_2018-11_c3.jpg": ("surgery-room-2", PHOTO, None),
    "sites_default_files_2018-11_c1.jpg": ("cabinet-red", PHOTO, None),
    "sites_default_files_2018-11_c2.jpg": ("sterilization", PHOTO, None),
    "sites_default_files_2017-10_1-1_0.jpg": ("cabinet-kavo", PHOTO, None),
    "sites_default_files_2017-10_9_1.jpg": ("reception-lviv", PHOTO, None),
    "sites_default_files_2017-10_8_1.jpg": ("lounge-lviv", PHOTO, None),
    "sites_default_files_2017-10_01.jpg": ("hall-lviv", PHOTO, None),
    "sites_default_files_2017-10_why1-1.jpg": ("dco-kyiv", PHOTO, None),
    "sites_default_files_2017-10_2-1_1.jpg": ("facade-kyiv", PHOTO, None),
    "themes_clinic_img_clinic_lviv.webp": ("facade-lviv", PHOTO, None),
    "sites_default_files_2017-12_a1.jpg": ("cabinet-surgery", PHOTO, None),
    # Люди
    "themes_clinic_img_news1.webp": ("hygiene-visit", PHOTO, None),
    "themes_clinic_img_news2.webp": ("book-reading", PHOTO, None),
    "sites_default_files_2017-10_h2.jpg": ("smile-senior", PHOTO, None),
    "themes_clinic_brekety_images_new-photos.webp": ("before-after-veneers", [848], None),
    # Історія / нагороди
    "sites_default_files_inline-images_history-1.jpg": ("award-ada", [468], None),
    "sites_default_files_inline-images_h3.jpg": ("award-kavo", [338], None),
    "sites_default_files_2024-02_foto_bolgarskoi_kliniki_dlya_nasha_istoriya.jpeg": ("clinic-sofia", [800], None),
    # Книги
    "sites_default_files_book-cover.jpg": ("book-kids", [627], None),
    "themes_clinic_img_book.png": ("book-prof", [311], None),
}

# Characters drawn on white backgrounds: we key the white out (flood fill from
# the image border only, so white areas inside the drawing survive).
CUTOUTS = {
    "sites_default_files_2017-09_child-1.png": ("char-bunny", 360),
    "sites_default_files_2017-09_child-3.png": ("char-fluffy", 360),
    "sites_default_files_2017-09_child-2.png": ("char-girl", 220),
    "themes_clinic_img_zablotsky_portrait_2.webp": ("mascot", 520),
}


def save_widths(im, name, widths):
    for w in widths:
        target = im if im.width <= w else im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        suffix = f"-{w}" if len(widths) > 1 else ""
        path = os.path.join(OUT, f"{name}{suffix}.webp")
        target.save(path, "WEBP", quality=78, method=6)
        print(f"  {path}  {target.size}")


def key_white(im, threshold=236):
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()
    seen = bytearray(w * h)
    q = deque()
    for x in range(w):
        q.append((x, 0)); q.append((x, h - 1))
    for y in range(h):
        q.append((0, y)); q.append((w - 1, y))
    while q:
        x, y = q.popleft()
        i = y * w + x
        if seen[i]:
            continue
        seen[i] = 1
        r, g, b, a = px[x, y]
        if min(r, g, b) < threshold:
            continue
        px[x, y] = (r, g, b, 0)
        if x > 0: q.append((x - 1, y))
        if x < w - 1: q.append((x + 1, y))
        if y > 0: q.append((x, y - 1))
        if y < h - 1: q.append((x, y + 1))
    bbox = im.getbbox()
    return im.crop(bbox) if bbox else im


def main(src):
    os.makedirs(OUT, exist_ok=True)
    for fname, (name, widths, crop) in IMAGES.items():
        p = os.path.join(src, fname)
        if not os.path.exists(p):
            print("missing", p)
            continue
        im = Image.open(p)
        im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") and fname.endswith(".png") else im.convert("RGB")
        if crop:
            l, t, r, b = crop
            im = im.crop((int(im.width * l), int(im.height * t), int(im.width * r), int(im.height * b)))
        print(name)
        save_widths(im, name, widths)
    for fname, (name, width) in CUTOUTS.items():
        p = os.path.join(src, fname)
        if not os.path.exists(p):
            print("missing", p)
            continue
        im = Image.open(p)
        im = im.convert("RGBA") if im.mode == "RGBA" else key_white(im)
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        print(name)
        save_widths(im, name, [width])


if __name__ == "__main__":
    main(sys.argv[1])
