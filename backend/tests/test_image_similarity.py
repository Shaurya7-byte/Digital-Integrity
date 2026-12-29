import unittest

from io import BytesIO

import numpy as np

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from main import app
from services.image_similarity import MAX_FILE_BYTES, compare_images


client = TestClient(app)

ENDPOINT = "/api/v1/images/compare"


def scene(seed):
    """A detailed synthetic picture. Each seed gives a different one."""

    random = np.random.default_rng(seed)
    image = Image.new("RGB", (640, 480), tuple(random.integers(60, 200, 3).tolist()))
    draw = ImageDraw.Draw(image)

    for _ in range(90):
        x, y = random.integers(0, 600), random.integers(0, 440)
        width, height = random.integers(15, 140, 2)
        colour = tuple(random.integers(0, 256, 3).tolist())
        shape = draw.rectangle if random.random() < 0.5 else draw.ellipse
        shape([int(x), int(y), int(x + width), int(y + height)], fill=colour)

    return image.filter(ImageFilter.GaussianBlur(0.8))


def encode(image, file_format="PNG", **options):
    buffer = BytesIO()
    image.save(buffer, file_format, **options)

    return buffer.getvalue()


class TestImageEngine(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.image = scene(1)
        cls.original = encode(cls.image)

    def compare(self, image, **options):
        return compare_images(self.original, encode(image, **options))

    def test_identical(self):
        result = self.compare(self.image, file_format="WEBP", lossless=True)
        self.assertEqual(result["verdict"], "Identical")
        self.assertEqual(result["similarity_score"], 1.0)

    def test_edited_copies(self):
        edits = {
            "recompressed": self.compare(self.image, file_format="JPEG", quality=25),
            "resized": self.compare(self.image.resize((320, 240))),
            "grayscale": self.compare(self.image.convert("L")),
            "brighter": self.compare(ImageEnhance.Brightness(self.image).enhance(1.3)),
        }

        for name, result in edits.items():
            with self.subTest(name):
                self.assertEqual(result["verdict"], "Near-duplicate")

    def test_mirror_and_rotation(self):
        mirrored = self.compare(self.image.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
        self.assertEqual(mirrored["verdict"], "Near-duplicate")
        self.assertEqual(mirrored["signals"]["hash_orientation"], "mirrored")

        rotated = self.compare(self.image.rotate(90, expand=True))
        self.assertEqual(rotated["verdict"], "Near-duplicate")

    def test_crop_reports_region(self):
        result = self.compare(self.image.crop((320, 0, 640, 240)))
        self.assertEqual(result["verdict"], "Partial match")

        left, top, right, bottom = result["matched_regions"]["original"]
        self.assertGreaterEqual(left, 0.48)
        self.assertLessEqual(bottom, 0.52)

    def test_mirrored_crop_region_uses_uploaded_coordinates(self):
        # The left half of the comparison holds the mirrored picture.
        copy = self.image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        page = Image.new("RGB", (1280, 480), "white")
        page.paste(copy, (0, 0))
        result = self.compare(page)

        self.assertTrue(result["signals"]["mirrored"])
        self.assertLessEqual(result["matched_regions"]["comparison"][2], 0.52)

    def test_unrelated_images(self):
        for seed in range(2, 8):
            with self.subTest(seed=seed):
                result = self.compare(scene(seed))
                self.assertEqual(result["verdict"], "No strong match")
                self.assertLess(result["similarity_score"], 0.5)

    def test_blank_images_are_inconclusive(self):
        result = compare_images(encode(Image.new("RGB", (200, 200), "white")),
                                encode(Image.new("RGB", (200, 200), "black")))
        self.assertEqual(result["verdict"], "Inconclusive")
        self.assertFalse(result["is_match"])

    def test_phone_orientation_is_applied(self):
        exif = Image.Exif()
        exif[274] = 6     # stored sideways, displayed upright
        stored = self.image.rotate(90, expand=True)
        result = self.compare(stored, exif=exif)
        self.assertEqual(result["verdict"], "Identical")

    def test_deterministic(self):
        crop = encode(self.image.crop((50, 50, 400, 400)))
        self.assertEqual(compare_images(self.original, crop),
                         compare_images(self.original, crop))


class TestImageAPI(unittest.TestCase):

    def post(self, original, comparison):
        return client.post(ENDPOINT, files={
            "original": ("a.png", original), "comparison": ("b.png", comparison)
        })

    def test_success(self):
        content = encode(scene(1))
        response = self.post(content, content)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["verdict"], "Identical")

    def test_bad_files(self):
        good = encode(scene(1))
        cases = {
            "empty": b"",
            "not an image": b"hello",
            "truncated": good[:len(good) // 2],
            "gif": encode(scene(1), "GIF"),
            "tiny": encode(Image.new("RGB", (8, 8))),
            "too many pixels": encode(Image.new("L", (6000, 5000))),
            "too large": b"0" * (MAX_FILE_BYTES + 1),
        }

        for name, content in cases.items():
            with self.subTest(name):
                self.assertEqual(self.post(good, content).status_code, 400)

    def test_missing_file(self):
        response = client.post(ENDPOINT, files={"original": ("a.png", encode(scene(1)))})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":

    unittest.main(verbosity=2)
