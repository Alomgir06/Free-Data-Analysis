"""A Word report of one result, written directly as Office Open XML, so no extra package is downloaded."""
import io
import re
import struct
import zipfile
from xml.sax.saxutils import escape, quoteattr

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
WIDE = 9070  # text width of an A4 page with 2.5 cm margins, in twentieths of a point
MOST = 60


def _t(s):
    return escape(re.sub("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", str(s)))


def para(text, style=None, keep=False):
    pr = (f'<w:pStyle w:val="{style}"/>' if style else "") + ("<w:keepNext/>" if keep else "")
    runs = '<w:br/>'.join(f'<w:t xml:space="preserve">{_t(x)}</w:t>' for x in str(text).split("\n"))
    return f"<w:p>{f'<w:pPr>{pr}</w:pPr>' if pr else ''}<w:r>{runs}</w:r></w:p>"


def table(columns, rows, right):
    n = len(columns)
    size = 17 if n <= 7 else 14 if n <= 11 else 11
    longest = [min(26, max([5, len(str(c))] + [len(str(r[j])) for r in rows])) for j, c in enumerate(columns)]
    w = [int(WIDE * x / sum(longest)) for x in longest]

    def cell(j, v, head):
        edge = '<w:tcBorders><w:top w:val="single" w:sz="8" w:color="444444"/><w:bottom w:val="single" w:sz="6" w:color="444444"/></w:tcBorders>' if head else ""
        jc = '<w:jc w:val="right"/>' if right[j] else ""
        bold = "<w:b/>" if head else ""
        return (f'<w:tc><w:tcPr><w:tcW w:w="{w[j]}" w:type="dxa"/>{edge}</w:tcPr><w:p><w:pPr><w:spacing w:before="30" w:after="30"/>{jc}</w:pPr>'
                f'<w:r><w:rPr>{bold}<w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr><w:t xml:space="preserve">{_t(v)}</w:t></w:r></w:p></w:tc>')
    line = lambda r, head=False: f"<w:tr><w:trPr><w:cantSplit/>{'<w:tblHeader/>' if head else ''}</w:trPr>{''.join(cell(j, v, head) for j, v in enumerate(r))}</w:tr>"
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{WIDE}" w:type="dxa"/><w:tblBorders><w:bottom w:val="single" w:sz="8" w:color="444444"/>'
            '<w:insideH w:val="single" w:sz="2" w:color="CCCCCC"/></w:tblBorders><w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar></w:tblPr>'
            f'<w:tblGrid>{"".join(f"<w:gridCol w:w=\"{x}\"/>" for x in w)}</w:tblGrid>{line(columns, True)}{"".join(map(line, rows))}</w:tbl>')


def picture(i, png, title, dpi):
    px, py = struct.unpack(">II", png[16:24])
    most_w, most_h = 5760000, 7200000  # 16 cm by 20 cm
    x, y = px / dpi * 914400, py / dpi * 914400
    k = min(1, most_w / x, most_h / y)
    x, y = int(x * k), int(y * k)
    a, p = "http://schemas.openxmlformats.org/drawingml/2006/main", "http://schemas.openxmlformats.org/drawingml/2006/picture"
    return (f'<w:p><w:pPr><w:keepNext/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{x}" cy="{y}"/>'
            f'<wp:docPr id="{i}" name="Figure {i}" descr={quoteattr(re.sub("[\x00-\x1f]", " ", str(title)))}/><a:graphic xmlns:a="{a}"><a:graphicData uri="{p}">'
            f'<pic:pic xmlns:pic="{p}"><pic:nvPicPr><pic:cNvPr id="{i}" name="figure{i}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="img{i}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{x}" cy="{y}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')


def _style(id, name, size, more="", based=True):
    return (f'<w:style w:type="paragraph" w:styleId="{id}"><w:name w:val="{name}"/>{"<w:basedOn w:val=\"Normal\"/>" if based else ""}<w:qFormat/>'
            f'<w:pPr>{more}</w:pPr><w:rPr>{"<w:b/><w:bCs/>" if id != "Caption" else "<w:i/>"}<w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr></w:style>')


STYLES = (HEAD + f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Nirmala UI"/><w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="en-US" w:bidi="bn-BD"/></w:rPr></w:rPrDefault>'
          '<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="264" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
          '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
          + _style("Title", "Title", 36, '<w:spacing w:after="160"/>')
          + _style("Heading1", "heading 1", 27, '<w:keepNext/><w:spacing w:before="320" w:after="100"/><w:outlineLvl w:val="0"/>')
          + _style("Heading2", "heading 2", 22, '<w:keepNext/><w:spacing w:before="200" w:after="80"/><w:outlineLvl w:val="1"/>')
          + _style("Caption", "caption", 19, '<w:spacing w:after="240"/>') + "</w:styles>")


def build(m, figures, dpi):
    """`m` holds the texts and tables as shown on the page; `figures` is a list of (title, png)."""
    b = [para(m["title"], "Title"), para(m["lead"])]
    if m.get("why"):
        b += [para("Why this test", "Heading1"), para(m["why"])]
    b += [para(n) for n in m["notes"]]
    if figures:
        b.append(para("Figures", "Heading1"))
        for i, (title, png) in enumerate(figures, 1):
            b += [picture(i, png, title, dpi), para(f"Figure {i}. {title}", "Caption")]
    if m["tables"]:
        b.append(para("Tables", "Heading1"))
        for i, t in enumerate(m["tables"], 1):
            b.append(para(f"Table {i}. {t['title']}", "Heading2"))
            b.append(table(t["columns"], t["rows"][:MOST], t["right"]) if t["rows"] else para("None."))
            if len(t["rows"]) > MOST:
                b.append(para(f"First {MOST} of {len(t['rows'])} rows. The Excel download has them all."))
            b.append(para(""))
    b.append(para("Draft text for your paper", "Heading1"))
    b.append(para("Written from templates using the numbers above. Please verify it before use."))
    for d in m["drafts"]:
        b += [para(d["title"], "Heading2"), para(d["text"])]
    b.append(para("How it was done", "Heading1"))
    b += [para(f"{i}. {s}") for i, s in enumerate(m["steps"], 1)]
    b.append(para("Versions: " + ", ".join(f"{k} {v}" for k, v in m["versions"].items()) + "."))
    if m.get("renamed"):
        b.append(para("Names in the tables were changed by the user after the analysis. The numbers were not."))
    b.append(para(m["made"]))
    doc = (HEAD + f'<w:document xmlns:w="{W}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"><w:body>'
           + "".join(b) + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1418" w:right="1418" w:bottom="1418" w:left="1418" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>')
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pack = "http://schemas.openxmlformats.org/package/2006"
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", HEAD + f'<Types xmlns="{pack}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>')
        z.writestr("_rels/.rels", HEAD + f'<Relationships xmlns="{pack}/relationships"><Relationship Id="r1" Type="{rel}/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/_rels/document.xml.rels", HEAD + f'<Relationships xmlns="{pack}/relationships"><Relationship Id="styles" Type="{rel}/styles" Target="styles.xml"/>'
                   + "".join(f'<Relationship Id="img{i}" Type="{rel}/image" Target="media/figure{i}.png"/>' for i in range(1, len(figures) + 1)) + "</Relationships>")
        z.writestr("word/styles.xml", STYLES)
        z.writestr("word/document.xml", doc)
        for i, (_, png) in enumerate(figures, 1):
            z.writestr(f"word/media/figure{i}.png", png)
    return out.getvalue()
