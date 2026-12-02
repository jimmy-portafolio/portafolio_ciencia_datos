# Genera plantilla_apa.docx: la plantilla de estilos (tipo APA 7) que usa informe.Rmd.
# Solo hace falta ejecutarlo si quieres cambiar la tipografía o los márgenes.
# Requisitos: pandoc y python-docx.
import subprocess
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn

subprocess.run(["pandoc", "-o", "base_pandoc.docx", "--print-default-data-file", "reference.docx"], check=True)
d = Document("base_pandoc.docx")
FUENTE = "Times New Roman"

def fuente(est, tam=12, negrita=None, cursiva=None, color=RGBColor(0, 0, 0)):
    est.font.name = FUENTE
    rpr = est.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = rpr.makeelement(qn("w:rFonts"), {}); rpr.append(rf)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), FUENTE)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        if rf.get(qn(a)) is not None: del rf.attrib[qn(a)]
    est.font.size = Pt(tam)
    if negrita is not None: est.font.bold = negrita
    if cursiva is not None: est.font.italic = cursiva
    if color is not None: est.font.color.rgb = color

def parrafo(est, interlineado=1.5, antes=0, despues=6, sangria=None, alin=None):
    f = est.paragraph_format
    f.line_spacing = interlineado
    f.space_before = Pt(antes); f.space_after = Pt(despues)
    if sangria is not None: f.first_line_indent = Cm(sangria)
    if alin is not None: f.alignment = alin

class _Estilos:
    """Busca estilos sin distinguir mayúsculas (pandoc los nombra distinto a Word)."""
    def __init__(self, base): self.base = base
    def _mapa(self): return {x.name.lower(): x for x in self.base}
    def __getitem__(self, n): return self._mapa()[n.lower()]
    def __iter__(self): return iter(self.base)
    def add_style(self, *a, **k): return self.base.add_style(*a, **k)
est = _Estilos(d.styles)
for nombre in ["Normal", "Body Text", "First Paragraph", "Compact", "Block Text"]:
    if nombre.lower() in [s.name.lower() for s in est]:
        fuente(est[nombre], 12); parrafo(est[nombre], 1.5, 0, 6)
        if nombre in ("Body Text", "First Paragraph"): est[nombre].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
parrafo(est["Compact"], 1.0, 0, 2)

# Títulos (niveles APA): 1 centrado en negrita, 2 a la izquierda en negrita, 3 negrita cursiva
for nombre, tam, alin, neg, cur in [("Heading 1", 14, WD_ALIGN_PARAGRAPH.CENTER, True, False),
                                    ("Heading 2", 12, WD_ALIGN_PARAGRAPH.LEFT, True, False),
                                    ("Heading 3", 12, WD_ALIGN_PARAGRAPH.LEFT, True, True),
                                    ("Heading 4", 12, WD_ALIGN_PARAGRAPH.LEFT, True, True)]:
    fuente(est[nombre], tam, neg, cur); parrafo(est[nombre], 1.5, 12, 6, alin=alin)
    est[nombre].paragraph_format.keep_with_next = True
for nombre in ["Title", "Subtitle", "Author", "Date", "Abstract"]:
    if nombre.lower() in [s.name.lower() for s in est]:
        fuente(est[nombre], 14 if nombre == "Title" else 12, True if nombre == "Title" else False)
        est[nombre].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
for nombre in ["Image Caption", "Table Caption", "Caption"]:
    if nombre.lower() in [s.name.lower() for s in est]:
        fuente(est[nombre], 11, None, True); parrafo(est[nombre], 1.0, 6, 6, alin=WD_ALIGN_PARAGRAPH.LEFT)

def nuevo(nombre, tam=12, neg=False, cur=False, alin=WD_ALIGN_PARAGRAPH.LEFT, inter=1.5, antes=0, despues=6, hang=None):
    s = est.add_style(nombre, WD_STYLE_TYPE.PARAGRAPH); s.base_style = est["Normal"]
    fuente(s, tam, neg, cur); parrafo(s, inter, antes, despues, alin=alin)
    if hang is not None:
        s.paragraph_format.left_indent = Cm(hang); s.paragraph_format.first_line_indent = Cm(-hang)
    return s
nuevo("Portada", 12, alin=WD_ALIGN_PARAGRAPH.CENTER, inter=1.15, despues=4)
nuevo("PortadaTitulo", 18, True, alin=WD_ALIGN_PARAGRAPH.CENTER, inter=1.15, antes=30, despues=30)
nuevo("PortadaInstitucion", 14, True, alin=WD_ALIGN_PARAGRAPH.CENTER, inter=1.15, despues=4)
nuevo("TituloTabla", 12, True, alin=WD_ALIGN_PARAGRAPH.LEFT, inter=1.0, antes=10, despues=0)
nuevo("SubtituloTabla", 12, False, True, alin=WD_ALIGN_PARAGRAPH.LEFT, inter=1.0, antes=0, despues=4)
nuevo("NotaAPA", 10, alin=WD_ALIGN_PARAGRAPH.LEFT, inter=1.0, antes=2, despues=10)
nuevo("Referencia", 12, alin=WD_ALIGN_PARAGRAPH.LEFT, inter=1.5, despues=0, hang=1.27)

sec = d.sections[0]
sec.page_width, sec.page_height = Cm(21.59), Cm(27.94)   # tamaño carta (Bolivia)
for lado in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, lado, Cm(2.54))
d.save("plantilla_apa.docx")
import os; os.remove("base_pandoc.docx")
print("plantilla_apa.docx creada")
