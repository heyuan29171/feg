"""Extract static text without running scripts or resolving external resources."""
from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SPECIAL = {".pptx", ".html", ".htm", ".pdf"}
PAGED = {".pptx": "slide", ".pdf": "page"}
REFERENCE = re.compile(r"^\s*(?:(#{1,6})\s*)?(?:参考文献|引用文献|References|Bibliography)\s*[:：]?\s*#*\s*$", re.I)
INLINE = re.compile(r"(\x60+)(?!\x60)(.+?)(?<!\x60)\1(?!\x60)")
QUOTES = re.compile(r'「[^」]*」|『[^』]*』|“[^”]*”|"[^"]*"')


@dataclass(frozen=True)
class Filters:
    quotes: bool = False
    code: bool = False
    references: bool = False
    allow: tuple[str, ...] = ()


class VisibleHTML(HTMLParser):
    """Keep inline text together and delimit block elements."""
    BLOCKS = set("address article aside blockquote br div footer header hr li main nav ol p pre section table td th tr ul h1 h2 h3 h4 h5 h6".split())
    VOID = set("area base br col embed hr img input link meta param source track wbr".split())

    def __init__(self, filters):
        super().__init__()
        self.omit = {"script", "style", "template", "noscript", "head", "title"}
        if filters.quotes:
            self.omit.update({"blockquote", "q"})
        if filters.code:
            self.omit.update({"code", "pre", "kbd", "samp"})
        self.hidden = []
        self.parts = []
        self.units = []
        self.heading = ""

    def flush(self):
        text = "".join(self.parts).strip()
        if text:
            self.units.append((self.start, self.heading + text))
        self.parts.clear()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self.hidden:
            if tag not in self.VOID:
                self.hidden.append(tag)
            return
        if tag in self.BLOCKS:
            self.flush()
        if (tag in self.omit or "hidden" in attrs or
                re.search(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b",
                          attrs.get("style") or "", re.I)):
            if tag not in self.VOID:
                self.hidden.append(tag)
            return
        if re.fullmatch("h[1-6]", tag):
            self.heading = "#" * int(tag[1]) + " "

    def handle_endtag(self, tag):
        if self.hidden:
            if tag in self.hidden:
                del self.hidden[len(self.hidden) - 1 - self.hidden[::-1].index(tag):]
            return
        if tag in self.BLOCKS:
            self.flush()
        if re.fullmatch("h[1-6]", tag):
            self.heading = ""

    def handle_data(self, data):
        if not self.hidden:
            if not self.parts and not data.strip():
                return
            if not self.parts:
                self.start = self.getpos()[0]
            self.parts.append(re.sub(r"\s+", " ", data))


def slides(path):
    # Slide numbers in filenames can differ from display order after rearranging.
    with ZipFile(path) as book:
        def xml(name):
            if book.getinfo(name).file_size > 16 * 1024 * 1024:
                raise ValueError(f"{name} 超出 16 MiB 限制")
            return ET.fromstring(book.read(name))

        ids = xml("ppt/presentation.xml").find("{*}sldIdLst")
        if ids is None:
            raise ValueError("找不到幻灯片目录")
        links = {r.attrib["Id"]: r.attrib["Target"]
                 for r in xml("ppt/_rels/presentation.xml.rels")
                 if r.attrib.get("Type", "").endswith("/slide") and
                 r.attrib.get("TargetMode") != "External"}
        for number, ref in enumerate(ids, 1):
            key = next((v for k, v in ref.attrib.items() if k.endswith("}id")), "")
            target = posixpath.normpath(posixpath.join("ppt", links[key])).lstrip("/")
            if not target.startswith("ppt/slides/"):
                raise ValueError("无效的幻灯片路径")
            for para in xml(target).iterfind(".//{*}p"):
                text = "".join((n.text or "") if n.tag.endswith("}t") else "\n"
                               for n in para.iter() if n.tag.endswith(("}t", "}br")))
                for line in text.splitlines():
                    yield number, line


def pdf_pages(path):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError("请先安装 pypdf 读取 PDF") from exc
    with path.open("rb") as stream:
        pages = PdfReader(stream).pages
        any_text = False
        for number, page in enumerate(pages, 1):
            text = (page.extract_text() or "").strip()
            if text:
                any_text = True
                for line in text.splitlines():
                    yield number, line
        if not any_text:
            raise ValueError("PDF 没有可提取的文字，图片扫描件请先做 OCR")


def word_units(path, filters, positions=None):
    """Scan XML paragraphs once, including merged/nested cells and shared headers."""
    try:
        from docx import Document
        from docx.oxml.ns import qn
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        from docx.text.paragraph import Paragraph
    except ImportError as exc:
        raise ValueError("请先安装 python-docx 读取 Word 文件") from exc
    doc = Document(str(path))
    stories = [("body", doc.element.body)]
    seen = set()
    types = {RT.HEADER: "header", RT.FOOTER: "footer"}
    for ref in doc.element.body.iter(qn("w:headerReference"), qn("w:footerReference")):
        rel = doc.part.rels[ref.get(qn("r:id"))]
        if rel.is_external or rel.reltype not in types:
            raise ValueError("无效的页眉或页脚引用")
        part = rel.target_part
        if part.partname not in seen:
            seen.add(part.partname)
            stories.append((types[rel.reltype], part.element))
    number = 0
    for kind, root in stories:
        def paragraphs():
            nonlocal number
            for index, node in enumerate(root.iter(qn("w:p")), 1):
                number += 1
                if any(p.tag in (qn("w:del"), qn("w:moveFrom")) for p in node.iterancestors()):
                    continue
                para = Paragraph(node, doc)
                style = (para.style.name if para.style else "").lower()
                if (filters.quotes and "quote" in style) or (filters.code and "code" in style):
                    continue
                if positions is not None:
                    positions[number] = {"part": kind, "paragraph": index,
                                         "in_table": next(node.iterancestors(qn("w:tc")), None) is not None}
                yield number, para.text
        # References in the body must not suppress headers or footers.
        yield from filtered(paragraphs(), filters, False)


def source(path, filters, encoding="auto"):
    suffix = path.suffix.lower()
    if suffix == ".pptx":
        yield from slides(path)
    elif suffix == ".pdf":
        yield from pdf_pages(path)
    elif suffix == ".docx":
        yield from word_units(path, filters)
    else:
        data = path.read_bytes()
        if encoding == "auto":
            encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        raw = data.decode(encoding)
        if "\x00" in raw:
            raise ValueError("含空字符，请检查文件格式和编码")
        if suffix in {".html", ".htm"}:
            html = VisibleHTML(filters)
            html.feed(raw)
            html.close()
            html.flush()
            yield from html.units
        else:
            yield from enumerate(raw.splitlines(), 1)


def filtered(units, options, markdown=True):
    fence = None
    references = None
    for number, raw in units:
        if markdown:
            marker = re.match(r"^(\x60{3,}|~{3,})(.*)$", raw.strip())
            if fence is not None:
                if marker and marker[1][0] == fence[0] and len(marker[1]) >= fence[1] and not marker[2].strip():
                    fence = None
                continue
            if marker:
                fence = (marker[1][0], len(marker[1]))
                continue
        if not raw.strip() or "feg:ignore" in raw:
            continue
        if options.references:
            ref = REFERENCE.fullmatch(raw)
            if ref:
                references = len(ref[1] or "")
                continue
            if references is not None:
                heading = re.match(r"^\s*(#{1,6})\s", raw)
                if not heading or len(heading[1]) > references:
                    continue
                references = None
        if options.quotes and raw.lstrip().startswith(">"):
            continue
        for enabled, pattern in ((options.code, INLINE), (options.quotes, QUOTES)):
            if enabled:
                raw = pattern.sub(lambda m: " " * len(m[0]), raw)
        for term in options.allow:
            raw = raw.replace(term, " " * len(term))
        if raw.strip():
            yield number, raw
