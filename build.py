#!/usr/bin/env python3
"""Static site generator for the redesigned zablotskyy.ua.

    python3 build.py            # builds into ./docs
    python3 build.py --serve    # builds and serves on http://localhost:8000

Content lives in:
  src/data.py           — clinic facts: locations, phones, services, navigation, FAQ
  src/content/*.md      — long-form texts for service / article pages
  src/templates/        — Jinja2 templates (base layout, partials, pages)
  src/static/           — CSS, JS, fonts, optimized images (copied to docs/assets)

All links are written relative to the current page, so the output works from any
sub-path (GitHub Pages, a staging folder, a CDN) without configuration.
"""
import html
import os
import posixpath
import re
import shutil
import sys
from datetime import date

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
OUT = os.path.join(ROOT, "docs")
# Public URL path the site is served from. "/" for its own domain; for a GitHub
# Pages project site pass e.g. --base /zablotskyy/. Only the 404 page needs it.
BASE = next((a.split("=", 1)[1] if "=" in a else sys.argv[i + 2]
             for i, a in enumerate(sys.argv[1:]) if a.startswith("--base")), "/")
if not BASE.endswith("/"):
    BASE += "/"
# --noindex: preview copies (e.g. GitHub Pages) must not compete with the real site in search.
NOINDEX = "--noindex" in sys.argv
sys.path.insert(0, SRC)

import data  # noqa: E402  (src/data.py)


# --------------------------------------------------------------------------
# Markdown briefs → structured page data
# --------------------------------------------------------------------------
def inline(text):
    """Escape and apply the tiny inline syntax used in briefs (**bold**)."""
    t = html.escape(text.strip(), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return Markup(t)


def parse_blocks(lines):
    """Paragraphs and bullet lists → list of {'type': 'p'|'ul', ...}."""
    blocks, para, items = [], [], []

    def flush():
        nonlocal para, items
        if para:
            blocks.append({"type": "p", "html": inline(" ".join(para))})
            para = []
        if items:
            blocks.append({"type": "ul", "items": [inline(i) for i in items]})
            items = []

    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            flush()
            continue
        if line.lstrip().startswith("- "):
            if para:
                blocks.append({"type": "p", "html": inline(" ".join(para))})
                para = []
            items.append(line.lstrip()[2:])
        else:
            if items:
                blocks.append({"type": "ul", "items": [inline(i) for i in items]})
                items = []
            para.append(line.strip())
    flush()
    return blocks


def slugify(text, i):
    return f"s{i + 1}"


def split_dash(text):
    """'Назва — значення' → (name, value). Uses the last ' — '."""
    if " — " in text:
        name, value = text.rsplit(" — ", 1)
        return name.strip(), value.strip().rstrip(".")
    return text.strip(), None


def parse_brief(path):
    raw = open(path, encoding="utf-8").read()
    page = {"title": "", "meta": "", "lead": "", "facts": [], "sections": [], "steps": [],
            "faq": [], "prices": [], "price_notes": [], "kids": [], "guarantee": [], "list": [],
            "timeline": [], "quotes": [], "principles": [], "terms": []}
    top = None
    sub = None
    buf = []

    def close_sub():
        nonlocal sub, buf
        if sub is not None:
            sub["blocks"] = parse_blocks(buf)
            page["sections"].append(sub)
        sub, buf = None, []

    top_buf = []

    def close_top():
        nonlocal top_buf
        name = top
        lines = [l for l in top_buf]
        top_buf = []
        if name is None:
            return
        n = name.lower()
        bullets = [l.strip()[2:] for l in lines if l.strip().startswith("- ")]
        if n in ("numbers",):
            for b in bullets:
                if "|" in b:
                    v, c = b.split("|", 1)
                    page["facts"].append({"value": v.strip(), "label": inline(c)})
        elif n == "steps":
            for l in lines:
                m = re.match(r"\s*\d+\.\s+(.*)", l)
                if m:
                    title, desc = (m.group(1).split(" — ", 1) + [""])[:2]
                    page["steps"].append({"title": inline(title), "text": inline(desc)})
        elif n == "faq":
            q = None
            for l in lines:
                if l.startswith("Q:"):
                    q = l[2:].strip()
                elif l.startswith("A:") and q:
                    page["faq"].append({"q": inline(q), "a": inline(l[2:])})
                    q = None
        elif n in ("prices", "terms/prices"):
            target_rows = page["prices"]
            for b in bullets:
                name_, value = split_dash(b)
                if value and len(value) < 40:
                    target_rows.append({"name": inline(name_), "value": value})
                elif not re.fullmatch(r"(?i)розрахунок у гривнях\.?", b.strip()):
                    page["price_notes"].append(inline(b))
            if n == "terms/prices":
                page["terms"] = parse_blocks(lines)
        elif n == "kids":
            page["kids"] = [inline(b) for b in bullets]
        elif n == "guarantee":
            text = " ".join(l.strip() for l in lines if l.strip())
            if text and not text.lower().startswith("немає"):
                page["guarantee"] = parse_blocks(lines)
        elif n == "timeline":
            for b in bullets:
                parts = [p.strip() for p in b.split("|")]
                if len(parts) == 3:
                    page["timeline"].append({"year": parts[0], "title": inline(parts[1]), "text": inline(parts[2])})
        elif n == "quotes":
            page["quotes"] = [inline(b.strip("«»")) for b in bullets]
        elif n == "principles":
            page["principles"] = [inline(b) for b in bullets]
        elif n == "what franchisee gets":
            page["list"] = parse_blocks(lines)

    for line in raw.splitlines():
        if line.startswith("# "):
            page["title"] = line[2:].strip()
        elif line.startswith("meta_description:"):
            page["meta"] = line.split(":", 1)[1].strip()
        elif line.startswith(("hero_lead:", "lead:")):
            page["lead"] = inline(line.split(":", 1)[1])
        elif line.startswith("key_facts:"):
            top = "numbers"
        elif line.startswith("## "):
            close_sub()
            close_top()
            top = line[3:].strip()
        elif line.startswith("### ") and top and top.lower() in ("sections", "story"):
            close_sub()
            sub = {"title": line[4:].strip(), "id": "", "blocks": []}
        elif sub is not None:
            buf.append(line)
        else:
            top_buf.append(line)
    close_sub()
    close_top()
    for i, s in enumerate(page["sections"]):
        s["id"] = slugify(s["title"], i)
    return page


# --------------------------------------------------------------------------
# Rendering helpers
# --------------------------------------------------------------------------
class Renderer:
    def __init__(self):
        self.env = Environment(
            loader=FileSystemLoader(os.path.join(SRC, "templates")),
            autoescape=select_autoescape(["html", "xml"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.env.globals.update(site=data.SITE, nav=data.NAV, services=data.SERVICES,
                                locations=data.LOCATIONS, cities=data.CITIES, year=date.today().year,
                                service_by_slug={s["slug"]: s for s in data.SERVICES})
        self.env.filters["tel"] = lambda p: re.sub(r"[^\d+]", "", p)
        self.env.filters["phone"] = data.format_phone
        self.pages = []

    def out_path(self, slug):
        return "index.html" if slug == "" else f"{slug}/index.html"

    def render(self, slug, template, out=None, **ctx):
        here = posixpath.dirname(self.out_path(slug))

        def url(target=""):
            anchor = ""
            if "#" in target:
                target, anchor = target.split("#", 1)
                anchor = "#" + anchor
            dest = "" if target in ("", "/") else target.strip("/") + "/"
            rel = posixpath.relpath(dest or ".", here or ".")
            rel = "" if rel == "." else rel + "/"
            return (rel or "./") + anchor

        def asset(path):
            return posixpath.relpath("assets/" + path, here or ".")

        def img(name, widths=None, alt="", cls="", sizes="100vw", loading="lazy", w=None, h=None, priority=False):
            files = data.IMAGE_SIZES.get(name)
            if files is None:
                raise KeyError(f"unknown image {name}")
            if files:
                srcset = ", ".join(f"{asset(f'img/{name}-{wd}.webp')} {wd}w" for wd in files)
                src = asset(f"img/{name}-{files[len(files) // 2]}.webp")
            else:
                srcset = ""
                src = asset(f"img/{name}.webp")
            dims = data.IMAGE_DIMS.get(name)
            attrs = [f'src="{src}"']
            if srcset:
                attrs.append(f'srcset="{srcset}" sizes="{sizes}"')
            attrs.append(f'alt="{html.escape(alt)}"')
            if dims:
                attrs.append(f'width="{dims[0]}" height="{dims[1]}"')
            if cls:
                attrs.append(f'class="{cls}"')
            if priority:
                attrs.append('fetchpriority="high"')
            else:
                attrs.append(f'loading="{loading}" decoding="async"')
            return Markup(f"<img {' '.join(attrs)}>")

        def og(name):
            files = data.IMAGE_SIZES.get(name) or []
            return f"{name}-{files[-1]}" if files else name

        tpl = self.env.get_template(template)
        html_out = tpl.render(url=url, asset=asset, img=img, og=og, slug=slug, noindex_all=NOINDEX,
                              canonical=data.SITE["domain"] + ("/" + slug if slug else "/"), **ctx)
        path = os.path.join(OUT, out or self.out_path(slug))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html_out)
        if out is None:
            self.pages.append(slug)
        print(f"  ✓ /{out or slug}")


def scan_images():
    """Find which responsive widths exist for every image name in static/img."""
    from PIL import Image

    sizes, dims = {}, {}
    folder = os.path.join(SRC, "static", "img")
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".webp"):
            continue
        m = re.match(r"(.+)-(\d+)\.webp$", f)
        if m and not m.group(1).startswith("char-"):
            name, w = m.group(1), int(m.group(2))
            sizes.setdefault(name, []).append(w)
        else:
            name = f[:-5]
            sizes.setdefault(name, [])
        with Image.open(os.path.join(folder, f)) as im:
            if name not in dims or im.width > dims[name][0]:
                dims[name] = im.size
    for k in sizes:
        sizes[k].sort()
    data.IMAGE_SIZES = sizes
    data.IMAGE_DIMS = dims


def build():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copytree(os.path.join(SRC, "static"), os.path.join(OUT, "assets"))
    scan_images()

    r = Renderer()
    briefs = {}
    for s in data.SERVICES + data.ARTICLES:
        briefs[s["slug"]] = parse_brief(os.path.join(SRC, "content", s["brief"]))

    r.render("", "pages/home.html", page={"title": data.SITE["title"], "meta": data.SITE["description"]},
             page_system=data.SYSTEM_PAGE)
    r.render("child-center", "pages/child-center.html", page=data.CHILD_PAGE)
    r.render("zablotskyy-system", "pages/system.html", page=data.SYSTEM_PAGE,
             faq_visit=[f for f in data.FAQ if f["cat"] == "visit"])
    r.render("services", "pages/services.html", page=data.SERVICES_PAGE)
    for s in data.SERVICES:
        b = briefs[s["slug"]]
        pool = {x["slug"]: x for x in data.SERVICES + data.ARTICLES + [data.CHILD_LINK]}
        related = [pool[k] for k in s.get("related", []) if k in pool]
        r.render(s["slug"], "pages/service.html", page=b, service=s, related=related)
    about = parse_brief(os.path.join(SRC, "content", "about.md"))
    r.render("about", "pages/about.html", page=about, reasons=data.REASONS)
    history = parse_brief(os.path.join(SRC, "content", "history.md"))
    r.render("history", "pages/history.html", page=history)
    for a in data.ARTICLES:
        r.render(a["slug"], "pages/article.html", page=briefs[a["slug"]], article=a)
    r.render("faq", "pages/faq.html", page=data.FAQ_PAGE, faq=data.FAQ)
    r.render("contacts", "pages/contacts.html", page=data.CONTACTS_PAGE)
    # 404 is served by the host for any missing URL, at any depth: links are made
    # relative to the site root and anchored with <base href> (see --base).
    r.render("", "pages/404.html", out="404.html", base_href=BASE,
             page={"title": "Сторінку не знайдено", "meta": "", "noindex": True})

    # Old Drupal URLs that were merged into new pages → tiny redirect pages
    for old, new in data.REDIRECTS.items():
        path = os.path.join(OUT, old, "index.html")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        depth = old.count("/") + 1
        target = "../" * depth + (new + "/" if new else "")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f'<!doctype html><meta charset="utf-8"><title>Переадресація</title>'
                    f'<link rel="canonical" href="{data.SITE["domain"]}/{new}">'
                    f'<meta name="robots" content="noindex"><meta http-equiv="refresh" content="0; url={target}">'
                    f'<a href="{target}">Перейти</a>')

    with open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for slug in r.pages:
            f.write(f"  <url><loc>{data.SITE['domain']}/{slug}</loc><lastmod>{date.today()}</lastmod></url>\n")
        f.write("</urlset>\n")
    with open(os.path.join(OUT, "robots.txt"), "w", encoding="utf-8") as f:
        if NOINDEX:
            f.write("User-agent: *\nDisallow: /\n")
        else:
            f.write(f"User-agent: *\nAllow: /\nSitemap: {data.SITE['domain']}/sitemap.xml\n")
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    print(f"Built {len(r.pages)} pages → {OUT}")


if __name__ == "__main__":
    build()
    if "--serve" in sys.argv:
        import http.server
        import functools
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=OUT)
        print("Serving on http://localhost:8000")
        http.server.ThreadingHTTPServer(("", 8000), handler).serve_forever()
