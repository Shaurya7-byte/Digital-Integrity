"""Small, repeatable near-duplicate benchmark. No image files are written.

With --photos use a private folder of independently reviewed, mutually
unrelated source images. One source per group. The supplied labels are an
assumption of this protocol, so audit the input folder before reporting results.
"""
import argparse
import hashlib
import io
from itertools import combinations
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.image_similarity import compare_images, load_image, ENGINE_VERSION, MAX_FILE_BYTES


def png(image, quality=None):
    buf=io.BytesIO()
    if quality is None:
        image.save(buf,"PNG")
    else:
        image.save(buf,"JPEG",quality=quality)
    return buf.getvalue()


def scene(seed):
    rng=np.random.default_rng(seed)
    canvas=Image.new("RGB",(480,360),"#f7f5f1")
    draw=ImageDraw.Draw(canvas)
    for _ in range(70):
        x,y=map(int, rng.integers((0,0),(450,330)))
        w,h=map(int, rng.integers(12,100,2))
        fn=(draw.ellipse,draw.rectangle,draw.rounded_rectangle)[int(rng.integers(3))]
        fn((x,y,x+w,y+h),fill=tuple(map(int,rng.integers(0,240,3))))
    return canvas.filter(ImageFilter.GaussianBlur(.7))


def edits(image):
    w,h=image.size
    crop=image.crop((w//4,h//4,3*w//4,3*h//4))
    yield "JPEG Q25",png(image,25)
    yield "Half size",png(image.resize((w//2,h//2)))
    yield "Mirror",png(image.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
    yield "Rotate 15 degrees",png(image.rotate(15,expand=True,fillcolor="white"))
    yield "Crop, 25% area",png(crop)
    yield "Mirrored crop",png(crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
    yield "Crop + brightness + JPEG",png(ImageEnhance.Brightness(crop).enhance(1.25),35)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--photos",type=Path)
    parser.add_argument("--count",type=int,default=12)
    args=parser.parse_args()
    if not 2<=args.count<=60:
        parser.error("Select 2 to 60 originals per run.")
    if args.photos:
        names=sorted(p for p in args.photos.iterdir() if p.is_file() and
                     p.suffix.lower() in (".jpg",".jpeg",".png",".webp"))
        if len(names)<args.count:
            parser.error("Supply enough unrelated originals or specify a smaller --count.")
        originals=[]
        for p in names[:args.count]:
            if p.stat().st_size>MAX_FILE_BYTES:
                parser.error("One source file exceeds 10 MiB.")
            im=Image.fromarray(load_image(p.read_bytes()))
            im.thumbnail((900,900))
            if min(im.size)<80:
                parser.error("Use photos with both sides at least 80 pixels after thumbnailing.")
            originals.append(im)
    else:
        originals=[scene(5100+i) for i in range(args.count)]
    encoded=[png(im) for im in originals]
    if len({hashlib.sha256(v).digest() for v in encoded})!=len(encoded):
        parser.error("Duplicate originals. Review the source folder.")
    print("Engine",ENGINE_VERSION, "|",len(originals),"originals |",
          "manually supplied" if args.photos else "synthetic scenes")
    print("Edited pairs count as detected for any positive verdict, including a partial match.")
    results={}
    for image,original in zip(originals,encoded):
        for name,edited in edits(image):
            results.setdefault(name,[]).append(compare_images(original,edited))
    hits=total=unknown=0
    for name,rows in results.items():
        count=sum(row["is_match"] for row in rows)
        unclear=sum(row["verdict"]=="Inconclusive" for row in rows)
        hits+=count
        total+=len(rows)
        unknown+=unclear
        print(f"{name:26} {count:3}/{len(rows)} matched | {unclear} inconclusive")
    false_alarms=neg_unknown=neg_count=0
    for first,second in combinations(encoded,2):
        report=compare_images(first,second)
        false_alarms+=report["is_match"]
        neg_unknown+=report["verdict"]=="Inconclusive"
        neg_count+=1
    print(f"Edited matches {hits}/{total}. Inconclusive positives {unknown}.")
    print(f"Unrelated alerts {false_alarms}/{neg_count}. Inconclusive negatives {neg_unknown}.")
    print("This measures the chosen sources and edits only. Pair outcomes share originals.")


if __name__=="__main__":
    main()
