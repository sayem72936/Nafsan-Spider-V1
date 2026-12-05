#!/usr/bin/env python3
"""Turns README.md into 'NAFSAN Spider V1 - Build Guide.pdf' (needs Google Chrome or Microsoft Edge).

Run:  python build_guide_pdf.py
"""
import base64
import html
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README = os.path.join(ROOT, "README.md")
OUT_PDF = os.path.join(ROOT, "NAFSAN Spider V1 - Build Guide.pdf")
BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]
# big drawings get their own landscape page
LANDSCAPE = {"Images/spider_2D_design_sheet.png", "Images/spider_wiring_diagram.png", "Images/guide/guide_00_parts_map.png"}


def img_src(path):
    with open(os.path.join(ROOT, path), "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"!\[(.*?)\]\((.+?)\)", lambda m: f'<img class="cell" src="{img_src(m.group(2))}" alt="{m.group(1)}">', s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r'(?<!href=")(https?://[^\s<)"]+)', r'<a href="\1">\1</a>', s)
    return s


def figure(alt, path):
    if path in LANDSCAPE:
        return (f'<section class="land"><img src="{img_src(path)}" alt="{html.escape(alt)}">'
                f'<p class="cap">{html.escape(alt)}</p></section>')
    cls = ' class="step"' if path.startswith("Images/guide/") else ""
    return f'<figure{cls}><img src="{img_src(path)}" alt="{html.escape(alt)}"></figure>'


def convert(md):
    lines = md.splitlines()
    out, i = [], 0
    para = []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):
            flush()
            j = i + 1
            code = []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                code.append(lines[j])
                j += 1
            out.append("<pre>" + html.escape("\n".join(code)) + "</pre>")
            i = j + 1
            continue
        m = re.match(r"!\[(.*?)\]\((.+?)\)", s)
        if m:
            flush()
            out.append(figure(m.group(1), m.group(2)))
            i += 1
            continue
        if s.startswith("#"):
            flush()
            lvl = len(s) - len(s.lstrip("#"))
            text = s[lvl:].strip()
            anchor = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
            out.append(f'<h{lvl} id="{anchor}">{inline(text)}</h{lvl}>')
            i += 1
            continue
        if s == "---":
            flush()
            i += 1
            continue
        if s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            t = "<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr></thead><tbody>"
            for r in rows[1:]:
                t += "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>"
            out.append(t + "</tbody></table>")
            continue
        if re.match(r"(\d+\.|-) ", s):
            flush()
            ordered = s[0].isdigit()
            items = []
            while i < len(lines):
                cur = lines[i]
                st = cur.strip()
                if re.match(r"(\d+\.|-) ", st):
                    items.append(re.sub(r"^(\d+\.|-) ", "", st))
                elif st and cur.startswith("  ") and items:
                    items[-1] += ("" if items[-1].endswith("\n\n") else " ") + st
                elif (not st and items and i + 1 < len(lines) and lines[i + 1].startswith("   ")
                      and lines[i + 1].strip()):
                    items[-1] += "\n\n"            # indented paragraph / image inside the same item
                else:
                    break
                i += 1

            def li(x):
                html_parts = []
                for chunk in x.split("\n\n"):
                    im = re.fullmatch(r"!\[(.*?)\]\((.+?)\)", chunk.strip())
                    html_parts.append(figure(im.group(1), im.group(2)) if im else inline(chunk))
                return "<br>".join(html_parts)
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{li(x)}</li>" for x in items) + f"</{tag}>")
            continue
        if not s:
            flush()
        else:
            para.append(s)
        i += 1
    flush()
    return "\n".join(out)


CSS = """
@page { size: A4; margin: 16mm 15mm 16mm 15mm; }
@page landscape { size: A4 landscape; margin: 10mm; }
* { box-sizing: border-box; }
body { font-family: 'Segoe UI', Arial, sans-serif; color: #263238; font-size: 10.5pt; line-height: 1.45; margin: 0; }
h1 { display: none; }
h2 { color: #e65100; font-size: 17pt; margin: 22pt 0 8pt; padding-bottom: 4pt; border-bottom: 2.5pt solid #ff9800;
     break-after: avoid; }
h2.newpage { break-before: page; margin-top: 0; }
h3 { color: #37474f; font-size: 12.5pt; margin: 14pt 0 5pt; break-after: avoid; }
h3.step { break-before: page; margin-top: 0; }
p { margin: 5pt 0; }
code { font-family: Consolas, monospace; font-size: 9pt; background: #fff3e0; color: #bf360c; padding: 0 3pt; border-radius: 3pt; }
pre { font-family: Consolas, monospace; font-size: 9pt; background: #263238; color: #eceff1; padding: 9pt 11pt;
      border-radius: 6pt; white-space: pre; break-inside: avoid; }
table { width: 100%; border-collapse: collapse; margin: 7pt 0 10pt; font-size: 9.3pt; break-inside: auto; }
tr { break-inside: avoid; }
th { background: #37474f; color: #fff; text-align: left; padding: 5pt 7pt; }
td { padding: 4.5pt 7pt; border-bottom: 0.6pt solid #cfd8dc; vertical-align: top; }
tbody tr:nth-child(even) td { background: #f5f7f9; }
td code, th code { white-space: nowrap; }
ol, ul { margin: 5pt 0 8pt; padding-left: 18pt; }
li { margin: 3pt 0; }
figure { margin: 8pt 0; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; max-height: 105mm; border-radius: 6pt; }
figure.step img { max-height: 125mm; }
img.cell { width: 100%; border-radius: 5pt; }
section.land { page: landscape; break-before: page; break-after: page; text-align: center; }
section.land h2, section.land h3 { text-align: left; margin-top: 0; }
section.land img { width: 100%; max-height: 160mm; object-fit: contain; }
section.land .cap { color: #78909c; font-size: 9pt; }
a { color: #1565c0; text-decoration: none; }
.cover { height: 263mm; display: flex; flex-direction: column; break-after: page; }
.cover .band { background: linear-gradient(135deg, #ff6d00, #ff9100); color: #fff; border-radius: 10pt; padding: 22pt 26pt; }
.cover .band .k { font-size: 11pt; letter-spacing: 3pt; opacity: .9; }
.cover .band .t { font-size: 40pt; font-weight: 800; line-height: 1.05; margin: 6pt 0; }
.cover .band .s { font-size: 13pt; }
.cover img { width: 100%; margin: 14pt 0 6pt; }
.cover .spec { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8pt; margin-top: 4pt; }
.cover .spec div { background: #fff3e0; border-radius: 8pt; padding: 8pt 10pt; }
.cover .spec b { display: block; color: #e65100; font-size: 13pt; }
.cover .spec span { font-size: 8.5pt; color: #5d4037; }
.toc { margin-top: auto; columns: 2; font-size: 10pt; }
.toc div { padding: 2pt 0; }
.toc b { color: #e65100; display: inline-block; width: 16pt; }
.intro { break-after: page; }
"""


def main():
    md = open(README, encoding="utf-8").read()
    # split off the header part (title, hero image, intro) so it becomes the cover + intro page
    head, body = md.split("\n---\n", 1)
    head_lines = head.splitlines()
    hero = next(re.match(r"!\[.*?\]\((.+?)\)", l).group(1) for l in head_lines if l.startswith("!["))
    intro_md = "\n".join(l for l in head_lines if not l.startswith("# ") and not l.startswith("!["))
    sections = re.findall(r"^## (\d+)\. (.+)$", body, flags=re.M)

    cover = f"""
<div class="cover">
  <div class="band"><div class="k">NAFSAN ROBOTICS · BUILD GUIDE</div><div class="t">SPIDER V1</div>
  <div class="s">3D-printed Bluetooth walking robot · Arduino Nano + expansion board · HC-05 · HC-SR04 · 8× SG90</div></div>
  <img src="{img_src(hero)}">
  <div class="spec">
    <div><b>237 × 217 × 98</b><span>mm standing (L × W × H)</span></div>
    <div><b>10 parts</b><span>on 2 beds of 200 × 200 mm, PLA, no supports</span></div>
    <div><b>8 servos</b><span>4 legs · trot + creep gaits · auto avoid</span></div>
    <div><b>Android app</b><span>MIT App Inventor, Bluetooth</span></div>
  </div>
  <div class="toc">{"".join(f'<div><b>{n}</b>{html.escape(t)}</div>' for n, t in sections)}</div>
</div>"""
    body_html = convert(body)
    # start the bigger chapters on a new page
    for n in ("6",):
        body_html = re.sub(rf'<h2 id="({n}-[^"]*)">', r'<h2 class="newpage" id="\1">', body_html, count=1)
    # every assembly step starts a new page: picture on top, instructions below
    body_html = re.sub(r'<h3 id="(step-\d-[^"]*)">', r'<h3 class="step" id="\1">', body_html)
    # a heading directly followed by a landscape drawing goes onto that landscape page
    body_html = re.sub(r'(<h([23]) [^>]*>.*?</h\2>)\s*<section class="land">', r'<section class="land">\1', body_html)
    doc = (f"<!doctype html><html><head><meta charset='utf-8'><title>NAFSAN SPIDER V1 - Build Guide</title>"
           f"<style>{CSS}</style></head><body>{cover}<div class='intro'><h2>About this robot</h2>"
           f"{convert(intro_md)}</div>{body_html}</body></html>")

    tmp_html = os.path.join(ROOT, "_build_guide.html")
    with open(tmp_html, "w", encoding="utf-8") as f:
        f.write(doc)
    exe = next(b for b in BROWSERS if os.path.exists(b))
    tmp_pdf = OUT_PDF + ".tmp.pdf"
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    "--allow-file-access-from-files", f"--print-to-pdf={tmp_pdf}",
                    "file:///" + tmp_html.replace("\\", "/")],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    os.remove(tmp_html)
    if not os.path.exists(tmp_pdf):
        raise SystemExit("PDF printing failed")
    try:
        os.replace(tmp_pdf, OUT_PDF)
    except PermissionError:
        raise SystemExit(f"'{os.path.basename(OUT_PDF)}' is open in another program. Close it and run again. "
                         f"(The new version is saved as {os.path.basename(tmp_pdf)})")
    print("wrote", OUT_PDF, f"({os.path.getsize(OUT_PDF) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
