"""Behaviour checks for counts, uploads, Unicode, lexical evidence and input errors."""
from io import BytesIO
from pathlib import Path
from random import Random
from unittest import TestCase
from zipfile import ZipFile

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from main import app
from services.document_text import Document, DocumentError, read_document, MAX_BYTES
from services.text_similarity import compare_documents, tokenize

DEMOS = Path(__file__).resolve().parents[2] / "demo_text"
LEFT = (DEMOS / "01_document.txt").read_text(encoding="utf-8")
RIGHT = (DEMOS / "02_reference.txt").read_text(encoding="utf-8")
LINE = (DEMOS / "04_sentence.txt").read_text(encoding="utf-8").strip()


def compare(a, b):
    return compare_documents(Document(a), Document(b), semantic=False)


def make_docx(body):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("word/document.xml", body)
    return stream.getvalue()


def make_pdf(text="", password=None, extra_blank=False):
    # A small selectable-text test fixture. No external readers or files required.
    writer = PdfWriter()
    page = writer.add_blank_page(width=600, height=400)
    if text:
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 10 Tf 10 280 Td ({text}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = stream
    if extra_blank:
        writer.add_blank_page(width=600, height=400)
    if password:
        writer.encrypt(password)
    result = BytesIO()
    writer.write(result)
    return result.getvalue()


class TestPhraseComparison(TestCase):
    def test_half_of_demo(self):
        report = compare(LEFT, RIGHT)
        self.assertEqual(report["document"]["coverage_percent"], 50)
        self.assertEqual(report["document"]["word_count"], 20)
        self.assertEqual(report["passage_count"], 1)
        record = report["passages"][0]
        self.assertEqual(record["word_count"], 10)
        self.assertEqual(record["document"]["start_word"], 1)
        self.assertEqual(record["reference"]["end_word"], 10)

    def test_case_marks_line_wrapping(self):
        outcome = compare("One TWO... three\nfour,five!", "one two three four five")
        self.assertTrue(outcome["same_word_sequence"])
        self.assertEqual(outcome["document"]["coverage_percent"], 100)

    def test_unicode(self):
        self.assertTrue(compare("गाँव के बच्चे स्कूल जाते हैं", "गाँव के बच्चे स्कूल जाते हैं।")["same_word_sequence"])
        self.assertFalse(compare("कल हम लोग यहाँ आए थे", "कल हम लोग वहाँ आए थे")["same_word_sequence"])
        self.assertTrue(compare("the café offers five menu options", "the cafe\u0301 offers five menu options")["same_word_sequence"])

    def test_direction_and_repeat(self):
        report = compare(LINE + " " + LINE, LINE + " This is separate original text")
        self.assertEqual(report["document"]["matched_words"], 20)
        self.assertEqual(report["reference"]["matched_words"], 10)
        self.assertEqual(report["reference"]["coverage_percent"], 66.67)
        self.assertFalse(report["same_word_sequence"])

    def test_short_shared_expression(self):
        result = compare("one two three four five", "one two three four six")
        self.assertEqual(result["document"]["matched_words"], 0)

    def test_moved_sequences_keep_full_coverage(self):
        x, y = "one two three four five", "blue red pink black green"
        result = compare(x+" "+y, y+" "+x)
        self.assertEqual(result["document"]["matched_words"], 10)
        self.assertFalse(result["same_word_sequence"])
        self.assertEqual(result["passage_count"], 2)
        self.assertEqual(result["passages"][0]["reference"]["start_word"], 6)

    def test_lexical_candidate_separate(self):
        result = compare(LINE, (DEMOS/"05_small_edits.txt").read_text(encoding="utf-8"))
        self.assertEqual(result["document"]["matched_words"], 0)
        self.assertEqual(len(result["similar_wording"]), 1)

    def test_unrelated(self):
        result = compare(LEFT, (DEMOS/"03_different.txt").read_text(encoding="utf-8"))
        self.assertEqual(result["passages"], [])
        self.assertEqual(result["similar_wording"], [])

    def test_limits_and_blank_input(self):
        for bad in ["", "all too short", "123\x00abc six seven eight nine ten", "x "*20001, "x"*120001]:
            with self.assertRaises(DocumentError):
                tokenize(bad)

    def test_repetitive_words_no_inflation(self):
        result = compare("word "*20000, "word "*50)
        self.assertEqual(result["document"]["matched_words"], 20000)
        self.assertEqual(result["reference"]["matched_words"], 50)
        self.assertLessEqual(len(result["passages"]), 30)
        self.assertTrue(result["warnings"])

    def test_seeded_coverage_against_independent_brute_force(self):
        # Repeated words and shifting boundaries can break interval counting.
        rng = Random(359)
        for _ in range(80):
            left, right = [[rng.choice("abc") for _ in range(rng.randint(8,30))] for _ in range(2)]
            right[2:7] = left[3:8]
            a, b = set(), set()
            for i in range(len(left)-4):
                for j in range(len(right)-4):
                    if left[i:i+5] == right[j:j+5]:
                        a.update(range(i,i+5))
                        b.update(range(j,j+5))
            report = compare(" ".join(left), " ".join(right))
            self.assertEqual(report["document"]["matched_words"], len(a))
            self.assertEqual(report["reference"]["matched_words"], len(b))
            for example in report["passages"]:
                self.assertEqual(example["document"]["text"], example["reference"]["text"])


class TestTextAPI(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def files(self, file1, file2=("reference.TXT", RIGHT.encode())):
        return self.client.post("/api/v1/text/compare-files", files={"document": file1, "reference": file2})

    def test_json_and_missing_fields(self):
        url = "/api/v1/text/compare"
        ok = self.client.post(url, json={"document": LEFT, "reference": RIGHT})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["document"]["coverage_percent"], 50)
        self.assertEqual(self.client.post(url, json={"document": LEFT}).status_code, 422)
        self.assertEqual(self.client.post(url, json={"document": 8, "reference": RIGHT}).status_code, 422)

    def test_plaintext_bom(self):
        result = self.files(("document.txt", LEFT.encode("utf-8-sig")))
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["document"]["coverage_percent"], 50)

    def test_short_text_message(self):
        response = self.files(("a.txt", b"one two"))
        self.assertEqual(response.status_code, 400)
        self.assertIn("at least 5", response.json()["detail"])

    def test_mixed_pdf_docx_and_table(self):
        docx = make_docx("""<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
        <w:body><w:tbl><w:tr><w:tc><w:p><w:r><w:t>The campus lib</w:t></w:r>
        <w:r><w:t>rary stores research papers in a digital archive.</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
        </w:body></w:document>""")
        result = self.files(("a.pdf",make_pdf(LINE, extra_blank=True)),("b.docx",docx))
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.json()["same_word_sequence"])
        self.assertTrue(any("pages 2" in w for w in result.json()["warnings"]))

    def test_scanned_or_encrypted_pdf(self):
        for sample in (make_pdf(), make_pdf(LINE, password="demo")):
            response = self.files(("a.pdf", sample))
            self.assertEqual(response.status_code, 400)
            self.assertTrue("OCR" in response.json()["detail"] or "Password" in response.json()["detail"])

    def test_oversize(self):
        with self.assertRaises(DocumentError):
            read_document("example.txt", b"X"*(MAX_BYTES+1))

    def test_bad_upload(self):
        for sample in [("a.pdf",b"wrong"),("a.docx",b"wrong"),("a.docx",make_docx(b"<bad>")),
                       ("a.txt",b""),("a.txt",b"\xff"),("a.rtf",b"one two three four five")]:
            result = self.files(sample)
            self.assertEqual(result.status_code, 400)
            self.assertNotIn("Traceback", result.text)
