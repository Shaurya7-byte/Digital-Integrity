# Detecting small unchanged crops

A cropped figure can contain too few distinctive points to pass the geometric check. In the classroom sample, a 128 × 96 crop from a 640 × 480 image had five aligned points. The normal check still requires 15. The ordinary image demo with 35 points still returns a partial match and a score near 0.697.

## What changed in image engine 1.2

Image similarity and Copyright review call the same engine. When the existing checks do not find a match and the inputs pass the detail check, the engine looks for a direct translation of the smaller image inside the larger one.

1. Select a row with many intensity transitions from the smaller image.
2. Use the grayscale row to find candidate positions in the larger image.
3. Compare **all three RGB channels of every pixel** in the smaller image with the candidate rectangle at the original display resolution. Phone orientation and transparent pixels have already been handled.
4. Only a complete match triggers the new evidence. Return one matching position with the right upload order. The app displays **Partial match** and **Exact crop verified**. The report outlines the whole smaller image and its matching rectangle.

The numeric evidence field reaches its maximum for verified containment. It measures neither the percentage of the larger picture reused nor the probability of infringement. The two images can come from a common source. A person must check authorship and permission.

## Results on generated examples

All edited queries are lossless, unscaled crops. For the separate comparison, 24 synthetic originals produced 72 crops at different offsets. Each crop was compared with its own original and the next, different original. The same original appears several times.

| Separate comparison | 1.1 matches | 1.2 matches | New pixel checks that located the crop | 1.2 alerts on unrelated pairs |
| --- | ---: | ---: | ---: | ---: |
| 96 × 72 | 1/24 | 24/24 | 23 | 0/24 |
| 120 × 90 | 6/24 | 24/24 | 18 | 0/24 |
| 160 × 120 | 17/24 | 24/24 | 7 | 0/24 |
| Total | 24/72 | 72/72 | 48 | 0/72 |

Both versions gave zero alerts on the 72 unrelated pairs. All 48 new boxes agreed with the generated crop coordinates. On the earlier development examples, the match count changed from 15/30 to 29/30. One small low-detail crop received **Inconclusive** and still needs manual review. The previous seven-edit experiment also passed with 84/84 matches and no false alarms on its 66 unrelated pairs.

These runs cover a narrow controlled case. They give no accuracy estimate for arbitrary photographs, screenshots or internet content. The fallback skips low-detail inputs and stops after 128 candidate positions or a comparison budget of 48 million pixels. Repetitive images can exceed that budget. Recompression, resizing or rotation can change pixels. The existing geometric and structure checks still handle those cases.

## Reproduce the experiment

From the extracted root after setup, run the following in PowerShell.

```powershell
.\.venv\Scripts\python.exe .\backend\training\evaluate_small_crops.py
```

To repeat with the previous local engine, add `--project` followed by the path to the trusted older root containing its `backend` folder. The script imports code from that copy. The demonstration fixtures and benchmark use no uploaded photographs or external services.

## Viva answer

> Small crops sometimes have too few keypoints for our first check. We keep the keypoint threshold and verify the smaller image pixel by pixel at possible positions inside the larger image. This recovered 48 missed pairs in one synthetic comparison. We still need independent real photographs to measure how well this generalises.
