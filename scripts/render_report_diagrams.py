"""Build editable SVG architecture figures and matching vector PDFs.

Run with Python plus reportlab and svglib. The SVGs are the editable
sources; PDF exports are included by XeLaTeX. Geometry uses a shared grid
and Times New Roman at a size intended for a full-width report figure.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report" / "figures"
INK, BLUE, TEAL, MUTED = "#17253A", "#2457A6", "#16786D", "#56657A"


class Figure:
    """Small deterministic SVG authoring helper with live grouped text."""

    def __init__(self, width: int, height: int):
        self.width, self.height = width, height
        self.parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
                      '<rect width="100%" height="100%" fill="white"/>']

    def text(self, x, y, label, size=27, weight="normal", color=INK, anchor="start"):
        self.parts.append(f'<text x="{x}" y="{y}" font-family="Times New Roman" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(label)}</text>')

    def box(self, name, x, y, w, h, title, lines=(), tint="#F5F7FA", color=INK):
        self.parts.append(f'<g id="{name}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{tint}" stroke="{color}" stroke-width="2"/>')
        self.text(x+20, y+37, title, 29, "bold", color)
        for i, line in enumerate(lines):
            self.text(x+20, y+74+32*i, line, 26)
        self.parts.append('</g>')

    def arrow(self, points, color=BLUE, dashed=False):
        self.parts.append(f'<polyline points="{" ".join(f"{x},{y}" for x,y in points)}" fill="none" stroke="{color}" stroke-width="3" stroke-dasharray="{("9 6" if dashed else "none")}"/>')
        x,y=points[-1]; px,py=points[-2]
        if x>px: tri=[(x,y),(x-12,y-6),(x-12,y+6)]
        elif x<px: tri=[(x,y),(x+12,y-6),(x+12,y+6)]
        elif y>py: tri=[(x,y),(x-6,y-12),(x+6,y-12)]
        else: tri=[(x,y),(x-6,y+12),(x+6,y+12)]
        self.parts.append(f'<polygon points="{" ".join(f"{a},{b}" for a,b in tri)}" fill="{color}"/>')

    def save(self, name):
        svg=OUT/f"{name}.svg"
        svg.write_text("\n".join(self.parts+['</svg>']), encoding="utf-8")
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.graphics import renderPDF
        from svglib.svglib import svg2rlg
        # macOS font paths are resolved at run time and are never embedded
        # as machine-specific paths in the resulting SVG/PDF.
        fonts=Path("/System/Library/Fonts/Supplemental")
        for family, file in [("Times New Roman", "Times New Roman.ttf"),
                             ("Times New Roman-Bold", "Times New Roman Bold.ttf")]:
            if (fonts/file).exists(): pdfmetrics.registerFont(TTFont(family, str(fonts/file)))
        pdfmetrics.registerFontFamily("Times New Roman", normal="Times New Roman", bold="Times New Roman-Bold")
        renderPDF.drawToFile(svg2rlg(str(svg)), str(OUT/f"{name}.pdf"))
        print(f"Wrote {name}.svg and {name}.pdf")


def system():
    """Show the actual component, network and shared-core boundaries."""
    f=Figure(1500, 900)
    f.text(35,42,"Chrome browser",33,"bold")
    f.text(575,42,"Local service · 127.0.0.1:8000",33,"bold")
    f.text(1130,42,"Shared Python core",33,"bold")
    f.box("collector",35,85,350,145,"Content scripts",["Collect links, URLs, handles", "Render highlights + evidence"])
    f.box("worker",35,305,350,145,"Service worker",["Batch /analyze requests", "Manual /llm-review only"])
    f.box("controls",35,520,350,145,"Popup and options",["Status, rescan, threshold", "Enable toggle, site whitelist"])
    f.arrow([(210,230),(210,305)])
    f.arrow([(210,520),(210,450)],dashed=True)
    f.text(35,705,"No detection logic in the extension",25,color=MUTED)

    f.box("api",575,85,370,145,"REST API",["/analyze → ordered verdicts", "Allowed browser origins"],tint="#EEF4FC",color=BLUE)
    f.box("admin",575,305,370,145,"Admin pages",["Dashboard, watchlist, rules", "Token-protected store edits"])
    f.box("review",575,520,370,145,"Review service",["Fresh pipeline evidence", "Page context → JSON verdict"])
    f.arrow([(385,345),(475,345),(475,160),(575,160)])
    f.text(398,145,"texts",25,color=BLUE)
    f.arrow([(575,200),(505,200),(505,390),(385,390)])
    f.text(398,422,"verdicts",25,color=BLUE)
    f.arrow([(385,435),(445,435),(445,590),(575,590)],dashed=True)
    f.text(395,510,"user click",24,color=BLUE)

    f.box("pipeline",1130,85,335,245,"DetectionPipeline",["L1  Normalization", "L2  Script mixing", "L3  Skeleton matching", "L4  Regex blocklist", "L5  Risk aggregation"],tint="#EDF6F3",color=TEAL)
    f.box("data",1130,520,335,145,"Shared data stores",["Unicode 16.0.0 files", "Trusted names + regex rules"],tint="#EDF6F3",color=TEAL)
    f.arrow([(945,160),(1130,160)],TEAL)
    f.text(975,145,"analyze",24,color=TEAL)
    f.arrow([(1297,520),(1297,330)],TEAL)
    f.arrow([(945,375),(1040,375),(1040,590),(1130,590)],TEAL,dashed=True)
    f.text(960,415,"read / edit",24,color=TEAL)
    f.arrow([(945,555),(1090,555),(1090,260),(1130,260)],TEAL)
    f.text(980,495,"evidence",24,color=TEAL)

    f.box("llm",35,755,350,110,"OpenCode Go",["deepseek-v4.1-flash"],tint="#FFFFFF")
    f.arrow([(760,665),(760,720),(210,720),(210,755)],dashed=True)
    f.text(400,705,"Optional outbound request",25,color=MUTED)
    f.box("cli",860,755,270,110,"Typer CLI",["check / batch / evaluate"])
    f.box("evaluation",1170,755,295,110,"Evaluation suite",["Methods + ablations"])
    f.arrow([(995,755),(995,690),(1110,690),(1110,295),(1130,295)],TEAL)
    f.arrow([(1320,755),(1480,755),(1480,290),(1465,290)],TEAL)
    f.save("arch-system")


def pipeline():
    """Show ordered stages and their evidence flowing into aggregation."""
    f=Figure(1450,960)
    f.text(45,45,"Input identifier",33,"bold")
    f.text(350,45,"link target / visible URL / username",27,color=MUTED)
    stages=[
        ("normalization",100,"L1  Normalize",["Decode host and punycode; preserve pre-normalization text", "Casefold + NFKC; compatibility and invisible-character findings"]),
        ("scripts",260,"L2  Analyze scripts",["Ignore Common / Inherited; inspect writing-system combinations", "More than one non-neutral script → mixed_scripts"]),
        ("skeleton",420,"L3  Match skeletons",["Try normalized and preserved text against the trusted-name index", "Different identifier + same skeleton → impersonation target"]),
        ("regex",580,"L4  Apply blocklist",["Match enabled regex rules to normalized and whitespace-stripped text", "Known-malicious address → user_rule finding"]),
    ]
    for key,y,title,lines in stages:
        f.box(key,45,y,1030,125,title,lines,tint="#F5F8FC",color=BLUE)
        f.arrow([(560,y+125),(560,y+160)],BLUE)
        f.arrow([(1075,y+65),(1220,y+65)],TEAL)
    f.arrow([(560,60),(560,100)],BLUE)
    f.parts.append(f'<line x1="1220" y1="165" x2="1220" y2="820" stroke="{TEAL}" stroke-width="3"/>')
    f.text(1255,335,"Structured",28,"bold",TEAL)
    f.text(1255,370,"findings",28,"bold",TEAL)
    f.text(1255,425,"Rule",26,color=MUTED)
    f.text(1255,460,"Evidence",26,color=MUTED)
    f.text(1255,495,"Positions",26,color=MUTED)
    f.box("risk",45,740,1030,155,"L5  Aggregate risk",["HIGH: trusted-name match or blocklist hit", "MEDIUM: script mixing, invisible characters or compatibility change", "LOW: no escalating finding"],tint="#EDF6F3",color=TEAL)
    f.arrow([(1220,820),(1075,820)],TEAL)
    f.text(45,940,"Output: risk + matched name + findings + per-character evidence",28,"bold")
    f.save("arch-pipeline")


if __name__ == "__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    system()
    pipeline()
