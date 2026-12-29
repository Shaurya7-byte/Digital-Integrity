"""Check the evidence record, exported PDF and invalid input behaviour together."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

from main import app

PROJECT = Path(__file__).resolve().parents[2]
TEXT = ("writing.txt", b"During the experiment our robot moved forward slowly.")
OTHER = ("reference.txt", b"Heavy rainfall delayed the morning train for hours.")


def sample(path):
    p = PROJECT / path
    return (p.name, p.read_bytes())


def flat(colour):
    out = BytesIO()
    Image.new("RGB", (96, 96), colour).save(out, format="PNG")
    return ("plain.png", out.getvalue())


class TestCopyrightReview(TestCase):
    client = TestClient(app)

    def request(self, submission=TEXT, reference=OTHER, kind="text", details=None):
        form = {"kind": kind}
        if details is not None:
            form["source_details"] = details if isinstance(details, str) else json.dumps(details)
        return self.client.post("/api/v1/copyright/review", data=form,
                                files={"submission": submission, "reference": reference})

    def report(self, *args, **kwargs):
        response = self.request(*args, **kwargs)
        self.assertEqual(response.status_code, 200, response.text[:160])
        self.assertEqual(response.headers["cache-control"], "no-store")
        payload = response.json()
        self.assertEqual(payload["analysis_status"], "success")
        record = payload["record"]
        self.assertFalse(record["source_verified"])
        pdf = b64decode(payload["pdf_base64"], validate=True)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        reader = PdfReader(BytesIO(pdf))
        pages = [page.extract_text() for page in reader.pages]
        self.assertGreaterEqual(len(pages), 2)
        self.assertTrue(all(record["review_id"] in page for page in pages))
        combined = "\n".join(pages)
        self.assertIn("cannot establish ownership", combined)
        for item in record["inputs"]:
            self.assertIn(item["sha256"], combined)
        return record, reader, combined

    def test_robot_pdf_evidence(self):
        first = sample("demo_documents/Robot-Submission.pdf")
        second = sample("demo_documents/Robot-Reference.pdf")
        record, pdf, text = self.report(first, second, details={"creator": "Student team"})
        self.assertEqual(len(pdf.pages), 2)
        self.assertEqual(record["summary"], "Shared phrases found")
        self.assertEqual(record["inputs"][0]["sha256"], sha256(first[1]).hexdigest())
        self.assertEqual(record["comparison"]["document"]["matched_words"], 20)
        for label in ("Student team", "25.00%", "20.00%", "words 39 to 58", "words 43 to 62",
                      "The controller stops both motors", "Closest sentence pair"):
            self.assertIn(label, text)

    def test_image_regions_and_two_previews(self):
        record, pdf, text = self.report(sample("demo_images/02_crop.png"),
                                        sample("demo_images/01_original.png"), "image")
        self.assertEqual(record["summary"], "Partial match")
        self.assertIn("Visual comparison", text)
        self.assertTrue(all(record["comparison"]["matched_regions"].values()))
        self.assertGreater(record["comparison"]["signals"]["keypoint_inliers"], 0)
        self.assertEqual(len(pdf.pages[1].images), 2)

    def test_inconclusive_image_requires_manual_review(self):
        record, _, text = self.report(flat("white"), flat("black"), "image")
        self.assertEqual(record["summary"], "Inconclusive")
        self.assertIn("Manual review", text)

    def test_identical_image_shortcut(self):
        picture = sample("demo_images/01_original.png")
        record, _, text = self.report(picture, picture, "image")
        self.assertEqual(record["summary"], "Identical")
        self.assertIn("Skipped", text)

    def test_no_shared_phrase_and_optional_metadata(self):
        record, _, text = self.report()
        self.assertEqual(record["source_details"]["permission"], "Unknown")
        self.assertIn("No shared five-word phrase", text)
        self.assertEqual(record["comparison"]["reference"]["coverage_percent"], 0)

    def test_source_details_do_not_change_the_match(self):
        notes = dict(credit="Credit visible", permission="Licence reported", title="Team study",
                     url="https://example.org/study", notes="Check project use.")
        a = self.report(TEXT, TEXT)[0]
        b, _, text = self.report(TEXT, TEXT, details=notes)
        self.assertEqual(a["comparison"], b["comparison"])
        self.assertNotEqual(a["review_id"], b["review_id"])
        self.assertNotEqual(a["next_checks"], b["next_checks"])
        self.assertEqual(b["summary"], "Same word sequence")
        for value in notes.values():
            self.assertIn(value, text)

    def test_negation_caution_kept_in_report(self):
        _, _, text = self.report(sample("demo_text/06_robot.txt"), sample("demo_text/08_negation.txt"))
        self.assertIn("Negation", text)

    def test_filenames_omit_local_paths(self):
        record, _, text = self.report(("private/folder/file.txt", TEXT[1]), OTHER)
        self.assertEqual(record["inputs"][0]["name"], "file.txt")
        self.assertNotIn("private/folder", text)

    def test_metadata_and_long_lines_wrap(self):
        _, pdf, text = self.report(details={"title": "W"*140, "notes": "W"*491+" endnote",
                                            "url": "https://example.org/"+"z"*268, "creator": "Sample 🌻"})
        self.assertIn("endnote", text)
        self.assertIn("[U+1F33B]", text)
        self.assertIn("outside its font", text)
        self.assertGreaterEqual(len(pdf.pages), 3)

    def test_invalid_or_sensitive_source_links(self):
        for url in ["ftp://example.org", "https://user:secret@example.org", "https://example.org/?token=abc",
                    "https://example.org#key", "https://a b.com", "https://site.org:99999", "http://"]:
            with self.subTest(url=url):
                response = self.request(details={"url": url})
                self.assertEqual(response.status_code, 400)
                self.assertNotIn("secret", response.text)

    def test_invalid_metadata(self):
        for note in ["{", {"title": "A"*141}, {"permission": "Guaranteed"}, {"authorised": True},
                     {"creator": "bad\x00name"}, {"notes": "a"*501}]:
            with self.subTest(note=note):
                self.assertEqual(self.request(details=note).status_code, 400)

    def test_bad_or_incomplete_inputs(self):
        for item in [("file.txt", b"x"), ("file.txt", b""), ("file.pdf", b"bad"),
                     ("big.txt", b"x"*(5*1024*1024+1)), ("file.exe", TEXT[1])]:
            self.assertEqual(self.request(item).status_code, 400)
        self.assertEqual(self.request(kind="image").status_code, 400)
        self.assertEqual(self.request(kind="video").status_code, 422)
        self.assertEqual(self.client.post("/api/v1/copyright/review", files={"submission": TEXT},
                                          data={"kind": "text"}).status_code, 422)
