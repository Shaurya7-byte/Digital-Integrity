"""Reproduce two synthetic exact-crop experiments with a local image engine.

Pass --project with the root of another trusted copy to repeat on that engine.
No files are written, no network or real photographs are used.
"""
import argparse
from pathlib import Path
import sys


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    backend = args.project.resolve() / "backend"
    if not (backend / "services" / "image_similarity.py").is_file():
        parser.error("Choose the project folder that contains backend.")
    sys.path.insert(0, str(backend))
    from training.evaluate_image_pairs import scene, png
    from services.image_similarity import compare_images, ENGINE_VERSION
    import cv2
    cv2.setNumThreads(1)
    print("Image engine", ENGINE_VERSION, "| synthetic crops at original resolution")

    for label, count, seed in [("Development", 10, 625000), ("Separate comparison", 24, 273265)]:
        scenes = [scene(seed + k) for k in range(count)]
        raw = [png(im) for im in scenes]
        print(label, "| source count", count)
        for w, h in [(96, 72), (120, 90), (160, 120)]:
            hits = uncertain = false_alarms = unsure = located = 0
            for i, im in enumerate(scenes):
                x, y = 170, 120
                if label != "Development":
                    x, y = (17+97*i) % (im.width-w+1), (89+161*i) % (im.height-h+1)
                    if i == 0:
                        x = y = 0
                    if i == 1:
                        x, y = im.width-w, im.height-h
                query = png(im.crop((x, y, x+w, y+h)))
                match = compare_images(query, raw[i])
                hits += match["is_match"]
                uncertain += match["verdict"] == "Inconclusive"
                info = match["signals"].get("exact_crop")
                if info:
                    if (info["x"], info["y"], info["width"], info["height"]) != (x, y, w, h):
                        raise RuntimeError(f"Unexpected box for source {seed + i}")
                    located += 1
                if label != "Development":
                    negative = compare_images(query, raw[(i+1) % count])
                    false_alarms += negative["is_match"]
                    unsure += negative["verdict"] == "Inconclusive"
            print(f"{w}x{h} | matches {hits}/{count} | manual review {uncertain} | exact boxes {located}")
            if label != "Development":
                print(f"  Other source | alerts {false_alarms}/{count} | manual review {unsure}")
    print("The same source appears in three pairs. These examples do not measure real-world accuracy.")


if __name__ == "__main__":
    run()
