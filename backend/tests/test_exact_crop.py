"""Check full containment, orientation, multiple representations and report evidence."""
from base64 import b64decode
from io import BytesIO
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
import numpy as np

from main import app
from services.image_similarity import compare_images, load_image, locate_exact_crop
from test_image_similarity import encode

FOLDER = Path(__file__).resolve().parents[2] / "demo_images"
LARGE = (FOLDER / "01_original.png").read_bytes()
SMALL = (FOLDER / "05_small_crop.png").read_bytes()


class TestExactCrop(TestCase):
    def test_small_demo_is_located(self):
        report = compare_images(SMALL, LARGE)
        self.assertEqual(report["verdict"], "Partial match")
        self.assertEqual(report["signals"]["exact_crop"],
                         {"x": 210, "y": 115, "width": 128, "height": 96, "contained_image": "original"})
        self.assertEqual(report["matched_regions"]["comparison"], [210/640,115/480,338/640,211/480])
        self.assertFalse(report["signals"]["identical_pixels"])

    def test_upload_order(self):
        report = compare_images(LARGE, SMALL)
        self.assertEqual(report["signals"]["exact_crop"]["contained_image"], "comparison")
        self.assertEqual(report["matched_regions"]["comparison"], [0,0,1,1])
        self.assertEqual(report["matched_regions"]["original"], [210/640,115/480,338/640,211/480])

    def test_one_changed_pixel_cannot_pass_rgb_verification(self):
        rgb = load_image(SMALL).copy()
        rgb[5, 5, 2] ^= 1
        report = compare_images(encode(Image.fromarray(rgb)), LARGE)
        self.assertIsNone(report["signals"]["exact_crop"])

    def test_ignore_same_gray_different_colour(self):
        small = np.zeros((40,64,3),dtype="uint8")
        large = np.zeros((58,84,3),dtype="uint8")
        gray = np.random.default_rng(77).integers(0,256,large.shape[:2],dtype="uint8")
        large[:, :, 0] = 1
        self.assertIsNone(locate_exact_crop(small, large, gray[:40,:64], gray))

    def test_edges_and_equal_width(self):
        gray = np.random.default_rng(44).integers(0,256,(120,98),dtype="uint8")
        rgb = np.repeat(gray[:,:,None],3,axis=2)
        for x,y,w,h in [(0,0,56,40),(0,63,98,57),(27,0,71,120),(59,81,39,39)]:
            section = np.s_[y:y+h,x:x+w]
            found = locate_exact_crop(rgb[section], rgb, gray[section], gray)
            self.assertEqual(found, dict(x=x, y=y, width=w, height=h))

    def test_uniform_background_needs_review(self):
        a,b = (encode(Image.new("RGB", size, "white")) for size in [(70,40),(400,300)])
        data = compare_images(a,b)
        self.assertIsNone(data["signals"]["exact_crop"])
        self.assertEqual(data["verdict"],"Inconclusive")

    def test_old_crop_still_reports_geometric_evidence(self):
        data = compare_images((FOLDER / "02_crop.png").read_bytes(), LARGE)
        self.assertEqual(data["verdict"], "Partial match")
        self.assertIsNone(data["signals"]["exact_crop"])
        self.assertGreaterEqual(data["signals"]["keypoint_inliers"], data["engine"]["inlier_threshold"])

    def test_route_agreement_and_report(self):
        client = TestClient(app)
        small,large = ("crop.png",SMALL), ("full.png",LARGE)
        a = client.post("/api/v1/images/compare",files={"original":small,"comparison":large})
        b = client.post("/api/v1/copyright/review",data={"kind":"image"},
                        files={"submission":small,"reference":large})
        self.assertEqual(a.status_code,200)
        self.assertEqual(b.status_code,200)
        bundle = b.json()
        self.assertEqual(a.json(), bundle["record"]["comparison"])
        doc = PdfReader(BytesIO(b64decode(bundle["pdf_base64"], validate=True)))
        self.assertIn("Exact crop",doc.pages[0].extract_text())
        self.assertIn("128 x 96 px",doc.pages[0].extract_text())
        self.assertEqual(len(doc.pages[1].images),2)
        self.assertIn("x = 210, y = 115", doc.pages[1].extract_text())
