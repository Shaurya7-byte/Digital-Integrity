# Image similarity · engine 1.2

[Small unchanged crops](14_exact_crop.md) describes the extra pixel check added after the 1.1 tests below.

The tool compares two supplied still images for visual reuse. For example, an illustration on a slide may contain a crop of an earlier illustration. The reviewer can inspect matching details in both pictures. The tool cannot identify who created either image or search the web for other copies.

## How it works

1. **Render the images.** Correct phone orientation and place transparent pixels on a white background. Equal displayed RGB pixels produce `Identical`. Files may differ in encoding or metadata.
2. **Compare the whole image.** A 64-bit perceptual hash (pHash) summarises the broad light and dark patterns. The code checks eight rotations and reflections. A distance of 10 bits or less supports a near-duplicate. A low-contrast or very simple image can lack enough detail for this check.
3. **Compare local details.** SIFT finds distinctive locations. RootSIFT normalises their descriptors. Matches must be convincing in both directions. RANSAC checks how many distinct locations agree on a single geometric transformation. This can find part of an image after a crop, a rotation or a reflection.
4. **Show the evidence.** The geometric check requires at least 15 distinct consistent locations. If their convex hull covers at least 55% of each image, geometry supports a near-duplicate. A smaller shared region can give a partial match when the hash check fails. Boxes outline the span of matching points. The exact reused area may be different. Colour overlap is for inspection only.

5. **Check for a small exact crop.** If the existing checks missed a detailed crop, compare all displayed RGB pixels at candidate offsets. The result can include a full matching rectangle in place of approximate keypoint boxes.

The engine uses classical computer vision. It needs no trained image model. The usual score represents the stronger of two hand-designed evidence scales. Identical displayed images and verified full containment receive maximum evidence with different verdicts. A match starts at 0.500. The score cannot estimate a probability of copying or a percentage of stolen pixels. Always read the verdict first.

| Verdict | How to use it |
| --- | --- |
| Identical | The displayed pixels match. Check the source and permission to reuse. |
| Near-duplicate | The broad structure or widely distributed details match. Inspect any edits. |
| Partial match | Inspect both boxes. A shared logo or background can also explain a match. |
| No strong match | The checks found insufficient overlap. A small crop or heavy edit may still be present. |
| Inconclusive | Too little visual detail for a reliable negative decision. Compare manually. |

## Reproduced issues in the submitted version

The team's original 12 image tests passed. Additional checks found two cases worth retaining as regression tests.

- A black-and-white split and a smooth gradient produced a near-duplicate score of 90.5% with zero aligned details. The revised hash check requires enough distinct corners. That pair now returns `Inconclusive`. This safeguard can also defer genuinely related simple graphics.
- In a noisy test pair, swapping upload order changed the decision from near-duplicate to no strong match. Both inputs now follow the same resize procedure and a consistent internal comparison order. The displayed regions are mapped back to the user's original order.

The revised interface labels inconclusive comparisons **Manual review**. It uses the same orientation and transparency handling for previews and boxes as the service. Animated uploads are rejected.

## API

Send two multipart files named `original` and `comparison` to `POST /api/v1/images/compare`. Supported still images are PNG, JPEG and WebP. Each file may be up to 10 MiB, with at least 32 pixels on each side and at most 24 million pixels. The application keeps no image archive. Upload handling may use temporary storage.

The response includes `verdict`, `is_match`, `similarity_score`, `signals`, `matched_regions`, `reasons` and `recommendation`. Check `verdict` when `is_match` is false because some comparisons need review. Boxes use fractions of the upright image in left, top, right, bottom order. A missing upload returns HTTP 422. An unreadable or unsupported image normally returns HTTP 400.

## Evidence for the review

| Evidence | Observation | Scope |
| --- | --- | --- |
| Original team's write-up | 1,114 of 1,120 edited pairs matched and 0 of 3,000 unrelated pairs triggered alerts | Reported for the earlier version. The underlying Imagenette inputs, pair list and evaluation script were absent from the submitted archive. These figures could not be independently reproduced. |
| Reviewed version 1.1 | 84 of 84 edits detected and 0 alerts on 66 unrelated pairs, with no inconclusive cases | A small synthetic demonstration using 12 generated scenes. Each source appears in several comparisons. |
| Automated checks | 18 image tests passed, including 6 new regression tests | These check implementation behaviour. They do not measure real-world accuracy. |

The synthetic run uses JPEG quality 25, half-size resizing, mirroring, a 15-degree rotation, a centred crop keeping 25% of the area, a mirrored crop and a crop with brightness and compression changes. Each positive verdict counts as a detection, including a partial match. The benchmark does not validate the exact verdict type or box accuracy.

Run the benchmark from the project root after [setup](../../README.md). To repeat the experiment with your own pictures, put 12 independent, unrelated originals you have permission to use in a separate directory. Supply that directory in the second command. Keep edited copies and the demo files outside the directory.

```powershell
.\.venv\Scripts\python.exe .\backend\training\evaluate_image_pairs.py
.\.venv\Scripts\python.exe .\backend\training\evaluate_image_pairs.py --photos "C:\EDI\independent_photos" --count 12
```

The script assumes different originals are unrelated. Review that assumption by hand. Every synthetic edit inherits the identity of its source.

## Research question for the team

Can combining whole-image structure with geometrically consistent local features improve crop detection while keeping false alerts low on similar templates, diagrams and logos?

1. Collect a fresh, labelled set of real photographs, diagrams and presentations. Include naturally edited copies as well as unrelated pairs with similar subjects. Decide how to label shared logos before scoring.
2. Keep each original and all its variants in the same split. Reserve independent sources for the final test. Freeze thresholds before seeing that test.
3. Compare pHash alone, geometric matching alone and the combined method on the same pairs. Report precision, recall, false-positive rate, number of manual reviews and coverage. Keep inconclusive cases visible in each class.
4. For crops with known regions, measure how much each predicted box overlaps the annotated region using intersection over union. Review errors and uncertainty by original image.

This is a proposed experiment. The existing demo does not establish superiority over another system or paper.
