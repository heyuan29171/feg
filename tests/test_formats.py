"""End-to-end CLI regression checks, including report coordinates."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from importlib.util import find_spec
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import scan


class FormatTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)

    def cli(self, path, *flags, profile="lexicon", status=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            result = scan.main([str(path), "--json", "--profile", profile, "--fail-on", "none", *flags])
        self.assertEqual(result, status, err.getvalue())
        return json.loads(out.getvalue() or "[]")

    @unittest.skipUnless(find_spec("docx"), "install python-docx")
    def test_word_tables_and_shared_stories(self):
        from docx import Document
        doc = Document()
        phrase = "值得注意的是"
        doc.add_paragraph("  " + phrase)
        table = doc.add_table(rows=1, cols=2)
        merged = table.cell(0, 0).merge(table.cell(0, 1))
        merged.text = phrase
        merged.add_table(rows=1, cols=1).cell(0, 0).text = phrase
        doc.add_paragraph(phrase, style="Quote")
        doc.add_paragraph("参考文献")
        doc.add_paragraph(phrase)
        doc.sections[0].header.paragraphs[0].text = phrase
        doc.sections[0].footer.paragraphs[0].text = phrase
        doc.add_section()
        path = self.path / "sample.docx"
        doc.save(path)
        hits = self.cli(path, "--exclude-quotes", "--exclude-references")
        self.assertEqual([x["part"] for x in hits], ["body"]*3+["header", "footer"])
        self.assertEqual([x["in_table"] for x in hits], [False, True, True, False, False])
        self.assertEqual(hits[0]["column"], 3)
        self.assertEqual(hits[3]["paragraph"], 1)
        self.assertEqual(len(self.cli(path)), 7)
        self.cli(path, "--no-docx", status=2)

    def test_decode_and_invalid_targets(self):
        path = self.path / "legacy.txt"
        phrase = "值得注意的是"
        path.write_text(phrase, encoding="gb18030")
        self.cli(path, status=2)
        self.assertEqual(len(self.cli(path, "--encoding", "gb18030")), 1)
        path.write_text(phrase, encoding="utf-16")
        self.assertEqual(len(self.cli(path)), 1)
        self.assertEqual(len(self.cli(path, str(self.path))), 1)
        self.assertEqual(len(self.cli(path, str(self.path / "missing.md"), status=2)), 1)
        binary = self.path / "unsupported.bin"
        binary.write_bytes(b"binary")
        self.cli(binary, status=2)
        (self.path / "~$locked.docx").write_bytes(b"lock file")
        self.assertEqual(len(self.cli(self.path)), 1)
        empty = self.path / "empty"
        empty.mkdir()
        self.cli(empty, status=2)

    def test_html(self):
        path = self.path / "test.HTML"
        path.write_text("""
        <head><title>值得注意的是</title></head>
        <script>值得注意的是</script><style>值得注意的是</style>
        <div hidden><p>值得注意的是</p></div><span style="display:none">值得注意的是</span>
        <div>值得<b>注意</b>的是</div>
        <blockquote>值得注意的是</blockquote>
        <pre><code>值得注意的是</code></pre>
        <h2>参考文献</h2><p>值得注意的是</p>
        <h2>附录</h2><p>值得注意的是</p>
        """, encoding="utf-8")
        hits = self.cli(self.path, "--exclude-quotes", "--exclude-code", "--exclude-references")
        self.assertEqual([(h["line"], h["id"]) for h in hits], [(5, "conn-notably"), (9, "conn-notably")])

    def test_pptx_order_and_grouped_runs(self):
        path = self.path / "test.pptx"
        with ZipFile(path, "w") as z:
            z.writestr("ppt/presentation.xml", '<root xmlns:r="urn:r"><sldIdLst>'
                       '<sldId r:id="a"/><sldId r:id="b"/></sldIdLst></root>')
            z.writestr("ppt/_rels/presentation.xml.rels", '<relationships>'
                       '<r Type="urn:x/slide" Id="a" Target="slides/slide10.xml"/>'
                       '<r Type="urn:x/slide" Id="b" Target="/ppt/slides/slide1.xml"/></relationships>')
            z.writestr("ppt/slides/slide10.xml", "<slide/>")
            z.writestr("ppt/slides/slide1.xml", '<a:tbl xmlns:a="urn:a"><a:p><a:r><a:t>值得</a:t></a:r>'
                       '<a:r><a:t>注意的是</a:t></a:r></a:p></a:tbl>')
            z.writestr("ppt/notesSlides/notesSlide1.xml", "<p>值得注意的是</p>")
        self.assertEqual([(h["slide"], h["match"]) for h in self.cli(path)], [(2, "值得注意的是")])

    @unittest.skipUnless(find_spec("pypdf") and find_spec("reportlab"), "install pypdf and reportlab")
    def test_pdf_page_number(self):
        from reportlab.pdfgen.canvas import Canvas
        path = self.path / "test.pdf"
        pdf = Canvas(str(path))
        pdf.drawString(50, 100, "First page")
        pdf.showPage()
        pdf.drawString(50, 140, "Heading")
        pdf.drawString(50, 100, "ReviewMe")
        pdf.save()
        config = self.path / "config.json"
        config.write_text('{"terms":[{"text":"ReviewMe"}]}', encoding="utf-8")
        hits = self.cli(path, "--config", str(config), profile="editorial")
        self.assertEqual([(h["page"], h["id"]) for h in hits], [(2, "custom-1")])

    @unittest.skipUnless(find_spec("pptx"), "install python-pptx")
    def test_real_presentation(self):
        from pptx import Presentation
        from pptx.util import Inches
        deck = Presentation()
        deck.slides.add_slide(deck.slide_layouts[6])
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_textbox(0, 0, Inches(3), Inches(1)).text = "值得注意的是"
        slide.shapes.add_table(1, 1, 0, Inches(2), Inches(3), Inches(1)).table.cell(0, 0).text = "值得注意的是"
        path = self.path / "slides.pptx"
        deck.save(path)
        self.assertEqual([hit["slide"] for hit in self.cli(path)], [2, 2])

    def test_config_and_quoted_input(self):
        doc = self.path / "sample.md"
        doc.write_text('“值得注意的是” \x60值得注意的是\x60\n> 值得注意的是\n'
                       '保留名词 待复查 总而言之\n## 参考文献\n待复查\n## 附录\n待复查', encoding="utf-8")
        config = self.path / "config.json"
        config.write_text(json.dumps({"allow": ["保留名词"], "terms": [
            {"text": "待复查", "severity": "high"}, {"text": "保留名词"}],
            "ignore_ids": [h["id"] for h in self.cli(doc) if h["match"] == "总而言之"]}), encoding="utf-8")
        flags = ("--config", str(config), "--exclude-quotes", "--exclude-code", "--exclude-references")
        for profile in ("lexicon", "editorial"):
            hits = self.cli(doc, *flags, profile=profile)
            self.assertEqual([(h["line"], h["column"], h["id"]) for h in hits],
                             [(3, 6, "custom-1"), (7, 1, "custom-1")])
        config.write_text('{"terms":[{"text":""}]}', encoding="utf-8")
        self.cli(doc, *flags, status=2)

    def test_unreadable_does_not_masquerade_as_clean(self):
        path = self.path / "broken.pptx"
        path.write_bytes(b"invalid zip")
        self.cli(path, status=2)

    def test_false_positive_corpus(self):
        docs = [
            "系统以质量为抓手，打通调度链路，打造智能服务生态。复测 12 次，平均需 30 毫秒。",
            "“以质量为抓手，打通调度链路，打造智能服务生态。”",
            "以质量为抓手，打通调度链路，打造智能服务生态。 <!-- feg:ignore -->",
            "同一天收到 3 份简历，将岗位要求写入 result.csv。",
        ]
        path = self.path / "false-positives.md"
        path.write_text("\n\n".join(docs), encoding="utf-8")
        self.assertEqual(self.cli(path, profile="editorial"), [])
