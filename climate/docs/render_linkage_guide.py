"""Run with Python 3 and pandoc on PATH to rebuild linkage-guide.html."""
import base64
import html
from pathlib import Path
import re
import subprocess
from urllib.parse import urljoin

DOCS = Path(__file__).resolve().parent
# Pin linked code, definitions and audit evidence to the documented workflow.
BASE = "https://github.com/peetmate/era-carob/blob/08068d6b88a41aefaa63b7beaa68e07eb7a44025/climate/docs/"


def repository_link(match):
    label, target = match.groups()
    return f"[{label}]({urljoin(BASE, target)})"


source = (DOCS / "linkage-guide.md").read_text(encoding="utf-8")
heading, body = source.split("\n", 1)
title = html.escape(heading.removeprefix("# "))
body = re.sub(r"\[([^\]\n]+)\]\(([^)]+)\)", repository_link, body)
rendered = subprocess.run(
    ["pandoc", "--from=gfm", "--to=html5", "--section-divs", "--wrap=none"],
    input=body, capture_output=True, check=True, text=True,
).stdout
sections = re.findall(r'<section id="([^"]+)" class="level2">\s*<h2>(.*?)</h2>', rendered)
contents = "\n".join(f'<li><a href="#{anchor}">{label}</a></li>' for anchor, label in sections)
root = DOCS.parents[1]
partners = (root / "docs/partners/banner.html").read_text().strip()
def embed_mark(match):
    encoded = base64.b64encode((root / match[1]).read_bytes()).decode("ascii")
    return f'src="data:image/png;base64,{encoded}"'

partners = re.sub(r'src="(docs/partners/[^"]+)"', embed_mark, partners)
style = """
.project-partners { display:flex; gap:1.25rem; align-items:center; flex-wrap:wrap; padding: .5rem 0 }
.project-partners img { width:auto; display:block }

* { box-sizing: border-box }
body { margin: 0; background: #fff; color: #192d29; font: 1rem/1.6 system-ui, sans-serif }
main { max-width: 64rem; margin: auto; padding: 2rem clamp(1rem,4vw,3rem) 5rem }
h1,h2,h3 { line-height: 1.2; text-wrap: balance }
h1 { font-size: clamp(2rem,5vw,3.25rem); max-width: 23ch }
h2 { margin-top: 2.4rem; border-top: 1px solid #bdcfc9; padding-top: 1rem }
p,li { max-width: 80ch }
a { color: #005b51; text-underline-offset: .17em }
nav { border-left: .25rem solid #518778; background: #eff6f3; padding: .8rem 1.2rem }
nav ul { margin: .3rem 0; padding-left: 1.2rem }
table { border-collapse: collapse; width: 100%; font-size: .94rem }
td,th { padding: .55rem .7rem; vertical-align: top; text-align: left; border-bottom: 1px solid #d7e3df }
th { background: #eaf3ee }
pre { padding: 1rem; background: #f1f5f3; overflow-x: auto }
td code { overflow-wrap: anywhere }
@media (max-width: 40rem) { table { display: block; overflow-x: auto } td { min-width: 8rem } }
html { scroll-padding-top: 1.5rem }
.layout { max-width: 88rem; margin:auto; display:grid; grid-template-columns:minmax(15rem,20rem) minmax(0,1fr); gap:2rem; padding:1rem }
main { min-width:0; width:100%; padding:1rem 1rem 5rem }
nav { align-self:start; position:sticky; top:1rem; max-height:calc(100vh - 2rem); overflow:auto; z-index:2 }
.mobile { display:none }
@media (max-width: 56rem) {
  html { scroll-padding-top: 4rem }
  .layout { display:block; padding:0 }
  .desktop { display:none }
  .mobile { display:block; top:0; max-height:60vh; box-shadow:0 1px 3px #bdd0c8 }
  summary { cursor:pointer; font-weight:600 }
}
@media print { .layout { display:block; padding:0 } nav.desktop, nav.mobile { display:none } main { max-width: none; padding: 0 } tr { break-inside: avoid } }
"""
toc = f'<ul>{contents}</ul>'
navigation = f"""<nav class="desktop" aria-label="Guide sections"><strong>On this page</strong>{toc}</nav>
<nav class="mobile" aria-label="Guide sections"><details><summary>On this page</summary>{toc}</details></nav>"""
page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{style}</style></head>
<body><div class="layout">{navigation}<main>{partners}<h1>{title}</h1>
{rendered}
</main></div>
<script>document.querySelector(".mobile").addEventListener("click", event => {{
  if (event.target.closest("a")) document.querySelector(".mobile details").open = false;
}});</script></body></html>
"""
(DOCS / "linkage-guide.html").write_text(page, encoding="utf-8")
