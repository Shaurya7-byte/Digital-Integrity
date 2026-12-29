"""Extra synthetic checks that supplement the image module's original tests."""
from io import BytesIO
from unittest import TestCase

import numpy as np
from PIL import Image

from services.image_similarity import compare_images, load_image
from test_image_similarity import encode, scene


class ImageRegressionTests(TestCase):
    def test_straight_edge_and_gradient_need_review(self):
        data = np.full((160, 160), 255, dtype="uint8")
        data[:, :80] = 0
        ramp = np.tile(np.linspace(0, 255, 160, dtype="uint8"), (160, 1))
        a, b = [encode(Image.fromarray(im)) for im in (data, ramp)]
        for first, second in ((a, b), (b, a)):
            info = compare_images(first, second)
            self.assertEqual(info["verdict"], "Inconclusive")
            self.assertFalse(info["is_match"])

    def test_different_encoding_identical_rendering(self):
        clear = Image.new("RGBA", (100,100), (25,5,100,0))
        white = Image.new("RGB", (100,100), "white")
        report = compare_images(encode(clear),encode(white))
        self.assertTrue(report["signals"]["identical_pixels"])
        self.assertFalse(report["signals"]["keypoints_checked"])

    def test_threshold_case_is_order_invariant(self):
        rng = np.random.default_rng(42)
        for _ in range(53):
            a = rng.integers(0, 256, (135,161), dtype="uint8")
            b = np.clip(a.astype(float)+rng.normal(0,55,a.shape),0,255).astype("uint8")
        first, second = encode(Image.fromarray(a)), encode(Image.fromarray(b))
        ab, ba = compare_images(first,second), compare_images(second,first)
        for field in ("verdict", "is_match", "similarity_score"):
            self.assertEqual(ab[field],ba[field])
        self.assertEqual(ab["signals"]["hash_distance"],ba["signals"]["hash_distance"])

    def test_swapped_crop_swaps_coordinates(self):
        original = scene(1)
        a,b=encode(original),encode(original.crop((320,0,640,240)))
        ab,ba=compare_images(a,b),compare_images(b,a)
        self.assertEqual(ab["verdict"],"Partial match")
        self.assertEqual(ab["verdict"],ba["verdict"])
        self.assertEqual(ab["similarity_score"],ba["similarity_score"])
        for left, right in (("original","comparison"), ("comparison","original")):
            self.assertEqual(ab["matched_regions"][left],ba["matched_regions"][right])
            self.assertEqual(ab["signals"]["coverage_"+left], ba["signals"]["coverage_"+right])

    def test_swapped_rotation_has_inverse_orientation(self):
        src=scene(4)
        a,b=encode(src),encode(src.rotate(90,expand=True))
        ab,ba=compare_images(a,b),compare_images(b,a)
        self.assertEqual(ab["signals"]["hash_orientation"], "rotated 270°")
        self.assertEqual(ba["signals"]["hash_orientation"], "rotated 90°")

    def test_animated_images_are_explicitly_rejected(self):
        one,two=Image.new("RGB",(64,64),"red"),Image.new("RGB",(64,64),"blue")
        buf=BytesIO()
        one.save(buf,format="PNG",save_all=True,append_images=[two],duration=100,loop=0)
        with self.assertRaisesRegex(ValueError,"still image"):
            load_image(buf.getvalue())
