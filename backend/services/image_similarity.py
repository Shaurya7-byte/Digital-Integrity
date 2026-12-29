"""Explainable image similarity detection.

The engine combines three checks and a fallback for exact crops.

1. Pixel comparison   - are the decoded images exactly the same?
2. Perceptual hash    - do they share the same overall structure? Survives
                        resizing, recompression, colour edits, flips and
                        90 degree rotations.
3. Keypoint geometry  - do SIFT details line up under one consistent
                        transformation? Survives crops, rotation and images
                        pasted into a larger one.

4. Exact crop        - verify every rendered RGB pixel of a smaller image
                        inside the other when existing checks find no match.

Colour similarity is reported as extra information and never affects the
verdict, because unrelated photos often share colours.
"""
from hashlib import sha256
from io import BytesIO
import warnings

import cv2
import numpy as np
from PIL import Image, ImageOps


ENGINE_VERSION = "1.2"

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 24_000_000
MIN_SIDE = 32
ALLOWED_FORMATS = ("PNG", "JPEG", "WEBP")

WORK_SIDE = 640          # longest side used for keypoint matching
MAX_KEYPOINTS = 1500
RATIO_TEST = 0.75        # Lowe's ratio test
RANSAC_PIXELS = 4.0

HASH_BITS = 64
HASH_THRESHOLD = 10      # maximum differing bits for a structural match
INLIER_THRESHOLD = 15    # minimum geometrically consistent keypoints
FULL_COVERAGE = 0.55     # both images covered: whole image, not a part
MIN_CONTRAST = 4.0       # below this, hashes describe noise

ORIENTATIONS = (
    ("original", False, 0),
    ("rotated 90°", False, 1),
    ("rotated 180°", False, 2),
    ("rotated 270°", False, 3),
    ("mirrored", True, 0),
    ("mirrored and rotated 90°", True, 1),
    ("mirrored and rotated 180°", True, 2),
    ("mirrored and rotated 270°", True, 3),
)


def load_image(content):
    """Validate uploaded bytes and return an upright RGB array."""

    if not content:
        raise ValueError("The image file is empty")

    if len(content) > MAX_FILE_BYTES:
        raise ValueError("The image file is larger than 10 MB")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)

            with Image.open(BytesIO(content), formats=ALLOWED_FORMATS) as image:

                # The header is checked before any pixels are decoded.
                if image.width * image.height > MAX_PIXELS:
                    raise ValueError("The image has more than 24 million pixels")

                if min(image.size) < MIN_SIDE:
                    raise ValueError("The image must be at least 32 x 32 pixels")

                if getattr(image, "is_animated", False):
                    raise ValueError("Please upload a still image, not an animation")
                image = ImageOps.exif_transpose(image)

                # Transparent areas are placed on white.
                image = image.convert("RGBA")
                canvas = Image.new("RGBA", image.size, "white")
                canvas.alpha_composite(image)

                return np.asarray(canvas.convert("RGB"))

    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ValueError("The image has more than 24 million pixels") from error

    except ValueError:
        raise

    except (OSError, SyntaxError, EOFError) as error:
        raise ValueError("The file is not a readable PNG, JPEG or WebP image") from error


def perceptual_hash(gray):
    """64-bit DCT hash (pHash) of a grayscale image."""

    small = cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA)
    low = cv2.dct(small.astype(np.float32))[:8, :8].flatten()

    # The first value is average brightness, so it is left out of the median.
    return low > np.median(low[1:])


def compare_hashes(gray_a, gray_b):
    """Smallest hash distance over the 8 flips and right-angle rotations."""

    # Contrast alone can be high even for a straight edge or smooth ramp.
    # Avoid interpreting such a sparse pattern as proof of image reuse.
    for gray in (gray_a,gray_b):
        small_gray = shrink(gray)
        if min(small_gray.shape) < 4 or small_gray.std() < MIN_CONTRAST:
            return None, "original"
        corners = cv2.goodFeaturesToTrack(small_gray, maxCorners=4, qualityLevel=0.01,
                                          minDistance=5, blockSize=3)
        if corners is None or len(corners) < 4:
            return None, "original"

    reference = perceptual_hash(cv2.resize(gray_a, (256, 256), interpolation=cv2.INTER_AREA))
    small = cv2.resize(gray_b, (256, 256), interpolation=cv2.INTER_AREA)
    best = (HASH_BITS + 1, "original")

    for name, mirrored, turns in ORIENTATIONS:
        view = np.fliplr(small) if mirrored else small
        view = np.ascontiguousarray(np.rot90(view, turns))
        distance = int(np.count_nonzero(reference != perceptual_hash(view)))

        if distance < best[0]:
            best = (distance, name)

    return best


def shrink(gray):
    scale = WORK_SIDE / max(gray.shape)

    if scale >= 1:
        return gray

    size = (max(1, round(gray.shape[1] * scale)),
            max(1, round(gray.shape[0] * scale)))

    return cv2.resize(gray, size, interpolation=cv2.INTER_AREA)


def find_keypoints(gray):
    if min(gray.shape) < 4:
        return None
    points, descriptors = cv2.SIFT_create(MAX_KEYPOINTS).detectAndCompute(gray, None)

    if descriptors is None or len(points) < 4:
        return None

    # RootSIFT normalisation makes descriptor distances more reliable.
    descriptors = np.sqrt(
        descriptors / (descriptors.sum(axis=1, keepdims=True) + 1e-7)
    ).astype(np.float32)

    return np.float32([point.pt for point in points]), descriptors


def hull_box(points, shape):
    """Area share and normalised bounding box of the matched points."""

    height, width = shape
    area = cv2.contourArea(cv2.convexHull(points)) / (height * width)
    left, top = points.min(axis=0)
    right, bottom = points.max(axis=0)

    box = [left / width, top / height, right / width, bottom / height]

    return float(area), [round(float(np.clip(v, 0, 1)), 4) for v in box]


def plausible(matrix, shape):
    """Reject transformations that fold or collapse the image."""

    if matrix is None or not np.isfinite(matrix).all():
        return False

    height, width = shape
    corners = np.float32([[0, 0], [width, 0], [width, height], [0, height]])
    mapped = cv2.perspectiveTransform(corners[None], matrix)[0]

    if not np.isfinite(mapped).all() or not cv2.isContourConvex(mapped):
        return False

    # Positive orientation: mirroring is handled by a separate attempt.
    scale = cv2.contourArea(mapped, oriented=True) / (width * height)

    return 0.01 < scale < 100


def match_geometry(features_a, features_b, shape_a, shape_b):
    empty = {"matches": 0, "inliers": 0, "coverage_a": 0.0, "coverage_b": 0.0,
             "region_a": None, "region_b": None}

    if features_a is None or features_b is None:
        return empty

    points_a, descriptors_a = features_a
    points_b, descriptors_b = features_b
    matcher = cv2.BFMatcher(cv2.NORM_L2)

    def ratio_matches(query, train):
        return {pair[0].queryIdx: pair[0].trainIdx
                for pair in matcher.knnMatch(query, train, k=2)
                if len(pair) == 2 and pair[0].distance < RATIO_TEST * pair[1].distance}

    forward = ratio_matches(descriptors_a, descriptors_b)
    backward = ratio_matches(descriptors_b, descriptors_a)
    pairs = [(a, b) for a, b in forward.items() if backward.get(b) == a]
    empty["matches"] = len(pairs)

    if len(pairs) < 8:
        return empty

    source = points_a[[a for a, _ in pairs]]
    target = points_b[[b for _, b in pairs]]

    cv2.setRNGSeed(0)     # same images, same answer
    matrix, mask = cv2.findHomography(source, target, cv2.RANSAC, RANSAC_PIXELS)

    if mask is None or not plausible(matrix, shape_a):
        return empty

    keep = mask.ravel().astype(bool)

    # Several keypoints can sit on one spot. Count distinct places only.
    places = min(len(np.unique(np.round(side[keep] / 3), axis=0))
                 for side in (source, target))

    if places < 4:
        return empty

    coverage_a, region_a = hull_box(source[keep], shape_a)
    coverage_b, region_b = hull_box(target[keep], shape_b)

    return {"matches": len(pairs), "inliers": places,
            "coverage_a": coverage_a, "coverage_b": coverage_b,
            "region_a": region_a, "region_b": region_b}


def compare_keypoints(gray_a, gray_b):
    """Match normally and against a mirrored copy, keeping the better one."""

    small_a, small_b = shrink(gray_a), shrink(gray_b)
    mirror_b = np.ascontiguousarray(np.fliplr(small_b))
    features_a = find_keypoints(small_a)

    normal = match_geometry(features_a, find_keypoints(small_b),
                            small_a.shape, small_b.shape)
    mirror = match_geometry(features_a, find_keypoints(mirror_b),
                            small_a.shape, small_b.shape)

    normal["mirrored"], mirror["mirrored"] = False, True

    if mirror["inliers"] <= normal["inliers"]:
        return normal

    # Report the region in the coordinates of the uploaded image.
    left, top, right, bottom = mirror["region_b"]
    mirror["region_b"] = [round(1 - right, 4), top, round(1 - left, 4), bottom]

    return mirror


def colour_similarity(image_a, image_b):
    histograms = []

    for image in (image_a, image_b):
        small = cv2.resize(image, (128, 128), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV)
        histogram = cv2.calcHist([hsv], [0, 1, 2], None, [12, 4, 4],
                                 [0, 180, 0, 256, 0, 256])
        histograms.append(histogram / histogram.sum())

    return float(np.minimum(*histograms).sum())


def hash_score(distance):
    """0 to 1. The decision threshold sits at 0.5."""

    if distance is None:
        return 0.0

    if distance <= HASH_THRESHOLD:
        return 1 - 0.5 * distance / (HASH_THRESHOLD + 0.5)

    # Unrelated images differ in about half of the bits.
    return max(0.0, 0.49 * (1 - (distance - HASH_THRESHOLD) / (24 - HASH_THRESHOLD)))


def keypoint_score(inliers):
    """0 to 1. The decision threshold sits at 0.5."""

    if inliers >= INLIER_THRESHOLD:
        return 1 - 0.5 * float(np.exp(-(inliers - INLIER_THRESHOLD) / 40))

    # Four points always fit a homography, so they are not evidence.
    return 0.49 * max(0, inliers - 4) / (INLIER_THRESHOLD - 4)


def locate_exact_crop(small, large, gray_small, gray_large):
    """Propose translations from one row, then verify all RGB pixels.

    Call only for detailed images that failed the ordinary matching checks.
    Repeated patterns can exhaust the work budget. In that case abstain
    from supplying extra evidence, never infer a match from the row alone.
    """
    h, w = gray_small.shape
    height, width = gray_large.shape
    if h > height or w > width or (h, w) == (height, width):
        return None
    # A row with many transitions is less likely to be a flat margin.
    samples = np.linspace(0, h - 1, min(32, h), dtype=int)
    rows = gray_small[samples, ::max(1, w // 512)]
    changes = np.count_nonzero(rows[:, 1:] != rows[:, :-1], axis=1)
    row = int(samples[changes.argmax()])
    anchor = gray_small[row].tobytes()
    canvas = gray_large.tobytes()
    start, stop = row * width, (height - h + row + 1) * width
    remaining = 2 * MAX_PIXELS
    for _ in range(128):
        pos = canvas.find(anchor, start, stop)
        if pos < 0:
            return None
        start = pos + 1
        y, x = divmod(pos, width)
        y -= row
        if x + w > width:
            continue  # The candidate spans two rows.
        if remaining < h * w:
            return None
        remaining -= h * w
        if np.array_equal(small, large[y:y+h, x:x+w]):
            return {"x": x, "y": y, "width": w, "height": h}
    return None


def compare_images(content_a, content_b):
    """Compare two encoded images and return a JSON-ready report."""

    image_a, image_b = load_image(content_a), load_image(content_b)
    gray_a = cv2.cvtColor(image_a, cv2.COLOR_RGB2GRAY)
    gray_b = cv2.cvtColor(image_b, cv2.COLOR_RGB2GRAY)

    identical = bool(np.array_equal(image_a, image_b))
    # RANSAC measures error in the target image. Always fit in the same
    # direction for a given pair, then return regions in the caller's order.
    # The digest only breaks size ties. It is never evidence of visual similarity.
    def order_key(gray):
        return (gray.size, gray.shape, sha256(memoryview(gray)).digest())

    reverse = order_key(gray_a) > order_key(gray_b)
    first, second = (gray_b, gray_a) if reverse else (gray_a, gray_b)
    distance, orientation = compare_hashes(first, second)
    if identical:
        geometry = {"matches": 0, "inliers": 0, "coverage_a": 0.0, "coverage_b": 0.0,
                    "mirrored": False, "region_a": None, "region_b": None}
    else:
        geometry = compare_keypoints(first, second)
    if reverse:
        for prefix in ("coverage_", "region_"):
            a, b = prefix + "a", prefix + "b"
            geometry[a], geometry[b] = geometry[b], geometry[a]
        # Reflections with quarter-turns are self-inverse.
        orientation = {"rotated 90°": "rotated 270°", "rotated 270°": "rotated 90°"}.get(
            orientation, orientation
        )

    hash_match = distance is not None and distance <= HASH_THRESHOLD
    point_match = geometry["inliers"] >= INLIER_THRESHOLD
    whole = min(geometry["coverage_a"], geometry["coverage_b"]) >= FULL_COVERAGE
    low_detail = distance is None

    regions = {
        "original": geometry["region_a"] if point_match else None,
        "comparison": geometry["region_b"] if point_match else None,
    }
    crop = None
    if not (identical or hash_match or point_match or low_detail):
        small, large = (image_b, image_a) if reverse else (image_a, image_b)
        crop = locate_exact_crop(small, large, first, second)
        if crop:
            small_key, large_key = ("comparison", "original") if reverse else ("original", "comparison")
            crop["contained_image"] = small_key
            x, y = crop["x"], crop["y"]
            height, width = second.shape
            regions[small_key] = [0.0, 0.0, 1.0, 1.0]
            regions[large_key] = [x / width, y / height,
                                  (x + crop["width"]) / width, (y + crop["height"]) / height]

    score = max(hash_score(distance), keypoint_score(geometry["inliers"]))
    reasons = []

    if identical:
        score = 1.0
        verdict = "Identical"
        reasons.append("The rendered pixels match after orientation correction and compositing on white.")

    elif hash_match or (point_match and whole):
        verdict = "Near-duplicate"

    elif point_match:
        verdict = "Partial match"

    elif crop:
        # Maximum evidence for containment. Whole-image equality is a separate verdict.
        score = 1.0
        verdict = "Partial match"
        reasons.append(f'Every pixel of the smaller {crop["width"]} x {crop["height"]} image '
                       'matches a rectangle in the larger image after display conversion.')
        reasons.append(f'The rectangle starts at x = {crop["x"]}, y = {crop["y"]} '
                       'measured from the top left of the larger image.')

    elif low_detail:
        verdict = "Inconclusive"
        reasons.append("At least one image has too few distinct features for a reliable comparison.")

    else:
        verdict = "No strong match"

    if hash_match and not identical:
        reasons.append(f"The overall structure matches: {distance} of "
                       f"{HASH_BITS} hash bits differ.")

        if orientation != "original":
            reasons.append(f"The comparison image matches when {orientation}.")

    if point_match and not identical:
        reasons.append(f"{geometry['inliers']} distinct details line up under "
                       "one consistent transformation.")

        if geometry["mirrored"] and not hash_match:
            reasons.append("The comparison image appears to be mirrored.")

        if verdict == "Partial match":
            reasons.append("Only part of the images lines up, which suggests "
                           "a crop, a collage or a shared object.")

    if verdict == "No strong match":
        reasons.append("Neither the overall structure nor the fine details "
                       "match strongly enough.")

    recommendation = {
        "Identical": "The displayed images match. Check their sources and permissions.",
        "Near-duplicate": "Likely the same image after editing. Review both and check the source.",
        "Partial match": "Review the outlined areas to see what the images share.",
        "Inconclusive": "Compare these images by eye.",
        "No strong match": "No strong visual match was found. Heavy edits can hide reuse.",
    }[verdict]

    # A single non-identical pair can still have equal perceptual hashes.
    # The verdict distinguishes this from exact rendered-pixel equality.

    return {
        "analysis_status": "success",
        "engine": {
            "name": "phash_sift_ransac",
            "version": ENGINE_VERSION,
            "hash_threshold": HASH_THRESHOLD,
            "inlier_threshold": INLIER_THRESHOLD,
        },
        "verdict": verdict,
        "is_match": verdict in ("Identical", "Near-duplicate", "Partial match"),
        "similarity_score": round(score, 4),
        "similarity_percentage": round(score * 100, 1),
        "is_calibrated_probability": False,
        "signals": {
            "identical_pixels": identical,
            "exact_crop": crop,
            "keypoints_checked": not identical,
            "hash_distance": distance,
            "hash_bits": HASH_BITS,
            "hash_orientation": orientation,
            "keypoint_matches": geometry["matches"],
            "keypoint_inliers": geometry["inliers"],
            "coverage_original": round(geometry["coverage_a"], 4),
            "coverage_comparison": round(geometry["coverage_b"], 4),
            "mirrored": geometry["mirrored"],
            "colour_similarity": round(colour_similarity(image_a, image_b), 4),
        },
        "matched_regions": regions,
        "images": {
            "original": {"width": image_a.shape[1], "height": image_a.shape[0]},
            "comparison": {"width": image_b.shape[1], "height": image_b.shape[0]},
        },
        "reasons": reasons,
        "recommendation": recommendation,
        "disclaimer": ("This is a research prototype. Visual similarity does not "
                       "establish copying, ownership or infringement."),
    }
