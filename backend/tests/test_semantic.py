"""Local model checks. These are regression cases, not accuracy estimates."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from main import app
from services import minilm
from services.document_text import Document
from services.text_similarity import compare_documents
from services.semantic_review import caution_notes

DEMOS = Path(__file__).resolve().parents[2] / "demo_text"
ROBOT, OTHER, NEG, LIBRARY = (file.read_text(encoding="utf-8").strip() for file in sorted(DEMOS.glob("0[6-9]*")))


def compare(first, second):
    return compare_documents(Document(first), Document(second))


class TestSemantic(TestCase):
    def test_reworded_with_no_exact_coverage(self):
        data = compare(ROBOT, OTHER)
        self.assertEqual(data["document"]["matched_words"], 0)
        self.assertEqual(data["reference"]["matched_words"], 0)
        self.assertEqual(data["similar_wording"], [])
        self.assertAlmostEqual(data["semantic"]["pairs"][0]["cosine"], .5634, delta=.002)

    def test_negation_warns_even_for_high_score(self):
        pair = compare(ROBOT, NEG)["semantic"]["pairs"][0]
        self.assertTrue(any("Negation" in v for v in pair["cautions"]))
        self.assertAlmostEqual(pair["cosine"], .8018, delta=.002)

    def test_unrelated_below_reworded(self):
        data = compare(ROBOT, LIBRARY)
        self.assertAlmostEqual(data["semantic"]["pairs"][0]["cosine"], -.0046, delta=.002)

    def test_identical_scores_one(self):
        pair = compare(ROBOT, ROBOT)["semantic"]["pairs"][0]
        self.assertEqual(pair["cosine"], 1)
        self.assertTrue(pair["same_text"])

    def test_warning_contraction(self):
        self.assertTrue(caution_notes("The motor won't turn.", "The motor will turn."))

    def test_number_warning(self):
        self.assertTrue(caution_notes("The fan runs for 2.5 hours.", "The fan runs for 25 hours."))

    def test_moved_reference_and_word_positions(self):
        pair = compare(ROBOT, LIBRARY + " " + OTHER)["semantic"]["pairs"][0]
        self.assertEqual(pair["reference"]["text"], OTHER)
        self.assertEqual(pair["reference"]["start_word"], 11)

    def test_english_limit(self):
        data = compare("गाँव के बच्चे स्कूल जाते हैं", LIBRARY)
        self.assertEqual(data["semantic"]["status"], "insufficient")
        self.assertFalse(data["semantic"]["pairs"])

    def test_score_is_symmetric_for_one_pair(self):
        self.assertAlmostEqual(compare(OTHER, ROBOT)["semantic"]["pairs"][0]["cosine"],
                               compare(ROBOT, OTHER)["semantic"]["pairs"][0]["cosine"], delta=.0002)

    def test_backend_works_offline_if_disabled(self):
        with patch.object(minilm, "embed", side_effect=AssertionError("unexpected model call")):
            response = TestClient(app).post("/api/v1/text/compare", json={
                "document": ROBOT, "reference": ROBOT, "semantic": False})
            self.assertEqual(response.json()["semantic"]["status"], "off")
            self.assertEqual(response.json()["document"]["coverage_percent"], 100)

    def test_failure_retains_coverage(self):
        with patch.object(minilm, "embed", side_effect=minilm.ModelUnavailable()):
            data = compare(ROBOT, ROBOT)
            self.assertEqual(data["semantic"]["status"], "unavailable")
            self.assertEqual(data["document"]["coverage_percent"], 100)

    def test_file_comparison(self):
        files = {"document": ("a.txt", ROBOT.encode()), "reference": ("b.txt", OTHER.encode())}
        client = TestClient(app)
        res = client.post("/api/v1/text/compare-files", files=files)
        self.assertAlmostEqual(res.json()["semantic"]["pairs"][0]["cosine"], .5634, delta=.002)
        res = client.post("/api/v1/text/compare-files", files=files, data={"semantic":"false"})
        self.assertEqual(res.json()["semantic"]["status"], "off")

    def test_too_many_subword_tokens(self):
        sentence = " ".join(["zqxzvby"]*60)
        data = compare(sentence, ROBOT)
        self.assertEqual(data["semantic"]["status"], "insufficient")
        self.assertIn("256-token", " ".join(data["semantic"]["warnings"]))
