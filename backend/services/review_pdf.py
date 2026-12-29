"""Local PDF export. Only draw plain text and decoded images, never user markup."""
from io import BytesIO
from pathlib import Path
from threading import Lock

from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from .image_similarity import load_image

FONTS = Path(__file__).resolve().parents[1] / "assets" / "inter"
R, B = "ReviewRegular", "ReviewBold"
for label, name in [(R, "Inter_400Regular.ttf"), (B, "Inter_700Bold.ttf")]:
    pdfmetrics.registerFont(TTFont(label, str(FONTS/name)))
GLYPHS = set(pdfmetrics.getFont(R).face.charWidths) & set(pdfmetrics.getFont(B).face.charWidths)
LOCK = Lock()
W, H = A4
X, RIGHT = 43, W-43
WIDTH = RIGHT-X
INK, MUTED, TEAL, BLUE = "#102E42", "#476174", "#07675E", "#315995"
LINE, MINT, PALE = "#D4E1E8", "#E5F5F0", "#EDF2FB"


def _lines(text, width, font, size):
    # Split unbroken URLs and long words. Keep every visible character.
    pending = ""
    for word in text.split():
        trial = pending + " " + word if pending else word
        if pdfmetrics.stringWidth(trial, font, size) <= width:
            pending = trial
            continue
        if pending:
            yield pending
        pending = ""
        size_used = 0
        for ch in word:
            w = pdfmetrics.stringWidth(ch, font, size)
            if size_used+w > width:
                yield pending
                pending, size_used = "", 0
            pending += ch
            size_used += w
    if pending:
        yield pending


class Evidence:
    def __init__(self, record):
        self.data = record
        self.out = BytesIO()
        self.c = Canvas(self.out, pagesize=A4, pageCompression=1)
        self.c.setTitle("Copyright review " + record["review_id"])
        self.c.setAuthor("Digital Integrity")
        self.issue = False
        self.page = 0
        self.section = ""

    def plain(self, text):
        cleaned = " ".join(str(text).split())
        if any(ord(ch) not in GLYPHS for ch in cleaned):
            self.issue = True
            return "".join(ch if ord(ch) in GLYPHS else f"[U+{ord(ch):04X}]" for ch in cleaned)
        return cleaned

    def draw(self, x, y, text, size=10, font=R, colour=INK):
        self.c.setFillColor(HexColor(colour))
        self.c.setFont(font, size)
        self.c.drawString(x, y, str(text))

    def rect(self, x, y, w, h, colour, radius=0):
        self.c.setFillColor(HexColor(colour))
        self.c.roundRect(x,y,w,h,radius,fill=1,stroke=0)

    def begin(self, section):
        if self.page:
            self.c.showPage()
        self.page += 1
        self.section = section
        self.rect(0,H-6,W,6,TEAL)
        self.rect(X,H-57,25,25,TEAL,6)
        for i, height in enumerate((7,15,11)):
            self.rect(X+5+i*6,H-52,3,height,"#FFFFFF",1)
        self.draw(X+34,H-49,"Digital Integrity",14,B)
        self.draw(RIGHT-126,H-47,"REVIEW  /  "+self.data["review_id"],9,B,TEAL)
        self.rect(X,49,WIDTH,1,LINE)
        self.draw(X,30,"Local comparison   /   For human review",9,R,MUTED)
        self.draw(RIGHT-44,30,f"Page {self.page}",9,B,MUTED)
        self.y = H-97
        self.draw(X,self.y,section,23,B)
        self.y -= 25

    def ensure(self, space):
        if self.y-space < 62:
            self.begin(self.section.split("  /  Continued")[0]+"  /  Continued")

    def para(self, text, size=10, colour=MUTED, gap=12):
        lines = list(_lines(self.plain(text), WIDTH, R, size))
        if len(lines) < 20:
            self.ensure(len(lines)*(size+4)+gap)
        for line in lines:
            self.ensure(size+4)
            self.draw(X,self.y,line,size,R,colour)
            self.y -= size+4
        self.y -= gap

    def heading(self, text, reserve=65):
        self.ensure(reserve)
        self.draw(X,self.y,text,13,B)
        self.y -= 19

    def row(self, label, text):
        lines = list(_lines(self.plain(text or "Not supplied"), WIDTH-124, R, 9.6))
        h = max(1,len(lines))*13.5+11
        self.ensure(min(125,h))
        self.rect(X,self.y+2,WIDTH,.65,LINE)
        self.y -= 13
        self.draw(X, self.y, label,9,B,MUTED)
        for line in lines:
            self.ensure(14)
            self.draw(X+124,self.y,line,9.6)
            self.y -= 13.5
        self.y -= 3

    def metrics(self, cards):
        self.ensure(100)
        w=(WIDTH-12)/2
        for i,(label, value, foot) in enumerate(cards):
            x=X+i*(w+12)
            self.rect(x,self.y-73,w,82,[MINT,PALE][i],9)
            self.draw(x+13,self.y-9,label,9,B,[TEAL,BLUE][i])
            self.draw(x+13,self.y-36,value,18,B)
            self.draw(x+13,self.y-58,foot,9,R,MUTED)
        self.y-=95

    def overview(self):
        data=self.data
        res=data["comparison"]
        self.begin("Copyright review")
        timestamp = data["created_utc"][:19].replace("T"," ")
        self.draw(X,self.y,data["kind"].upper()+"   /   "+timestamp+" UTC",9,B,TEAL)
        self.y-=27
        self.heading(data["summary"])
        if data["kind"] == "text":
            self.metrics([(label, f'{res[key]["coverage_percent"]:.2f}%',
                           f'{res[key]["matched_words"]:,} of {res[key]["word_count"]:,} words in shared phrases')
                          for key,label in (("document","SUBMISSION"),("reference","REFERENCE"))])
            self.para("Coverage counts each word position once in phrases of five or more words. Common wording and attributed quotations count too.")
        else:
            crop = res["signals"].get("exact_crop")
            if crop:
                self.metrics([("MATCH EVIDENCE", "Exact crop", "Every displayed RGB pixel matches"),
                              ("MATCHING REGION", f'{crop["width"]} x {crop["height"]} px', "Size in the larger image")])
                self.para("The smaller image appears inside the larger one. The match cannot establish which file came first or who created it.")
            else:
                points=res["signals"]["keypoint_inliers"] if res["signals"]["keypoints_checked"] else "Skipped"
                value = "Manual review" if res["verdict"]=="Inconclusive" else f'{res["similarity_score"]:.3f} / 1'
                self.metrics([("MATCH EVIDENCE",value,"Visual comparison of this pair"),
                              ("MATCHING DETAILS",str(points),"Distinct aligned image features")])
                self.para("The score measures visual evidence. It cannot show what fraction of an image was copied or who created it.")
        self.heading("Source details",100)
        self.para("Supplied by the reviewer. The application did not visit or verify the source.",9.5,gap=4)
        notes=data["source_details"]
        for key,label in [("title","Reference title"),("creator","Credited creator"),("url","Source link"),
                          ("credit","Attribution"),("permission","Permission record"),("notes","Reviewer notes")]:
            self.row(label,notes[key])
        self.y-=15
        self.heading("Checks for the reviewer",95)
        for i, action in enumerate(data["next_checks"],1):
            self.para(f"{i}.   {action}",10,INK,gap=6)
        self.y -= 6
        self.para(data["limitations"],9.7,TEAL)

    def text_evidence(self):
        res=self.data["comparison"]
        self.begin("Text comparison")
        pairs=res["passages"]
        if not pairs:
            self.para("No shared five-word phrase was found. Shorter quotations, translations or reworded passages may still be present.")
        else:
            count = res["passage_count"]
            summary = "One matching passage." if count == 1 else f"Showing {min(len(pairs),3)} of {count} matching passages."
            self.para(summary + " Positions start at word 1. Excerpts use normalized whitespace.")
        for idx, pair in enumerate(pairs[:3], 1):
            self.heading(f'Passage {idx}   /   {pair["word_count"]:,} words',100)
            for side, label in (("document","Submission"), ("reference","Reference")):
                part=pair[side]
                value=part["text"]
                if len(value)>280 or part["shortened"]:
                    value=value[:280]+" ... [excerpt shortened]"
                self.ensure(27+14*min(20,len(list(_lines(self.plain(value),WIDTH,R,10)))))
                self.draw(X,self.y,f'{label}   /   words {part["start_word"]:,} to {part["end_word"]:,}',9,B,
                          TEAL if side=="document" else BLUE)
                self.y-=15
                self.para(value,10,INK,10)
        sem=res["semantic"]
        self.y-=6
        if sem["pairs"]:
            pair=sem["pairs"][0]
            self.heading(f'Closest sentence pair   /   cosine {pair["cosine"]:.4f}',105)
            self.para("MiniLM ranks English sentence pairs. The closest pair can be unrelated or make opposing claims. This score does not change phrase coverage.",9.5,gap=5)
            for msg in pair["cautions"]:
                self.para(msg,10,"#864008",gap=5)
            for role,label in (("document","Submission"),("reference","Reference")):
                text=pair[role]["text"]
                self.row(label,text[:230]+(" ... [excerpt shortened]" if len(text)>230 else ""))
        else:
            self.para("Sentence comparison status — "+sem["status"]+".")
        warnings=res["warnings"]+sem["warnings"]
        if warnings:
            self.y-=12
            self.heading("Reading notes")
            for note in warnings:
                self.para(note,9.2,MUTED,gap=4)

    def image_evidence(self, contents):
        res=self.data["comparison"]
        self.begin("Visual comparison")
        crop = res["signals"].get("exact_crop")
        if crop:
            self.para("Red boxes show the complete smaller image and one matching rectangle in the larger image. Coordinates refer to the upright images at full resolution.")
        else:
            self.para("The previews show the supplied images after orientation correction. Any red outlines surround matching points and only approximate the shared region.")
        top=self.y-14
        frame_w=(WIDTH-14)/2
        for i, (part, key) in enumerate(zip(contents,("original","comparison"))):
            name=["Submission","Reference"][i]
            dims=res["images"][key]
            x=X+i*(frame_w+14)
            self.draw(x,self.y, f'{name}   /   {dims["width"]} x {dims["height"]} px',9,B,[TEAL,BLUE][i])
            self.rect(x,top-183,frame_w,190,"#EFF3F7",7)
            im=Image.fromarray(load_image(part))
            im.thumbnail((900,700))
            scale=min((frame_w-16)/im.width,172/im.height)
            wi,hi=im.width*scale,im.height*scale
            a,b=x+(frame_w-wi)/2, top-88-hi/2
            self.c.drawImage(ImageReader(im),a,b,wi,hi)
            box=res["matched_regions"][key]
            if box:
                l,t,r,d=box
                self.c.setStrokeColor(HexColor("#C42E20"))
                self.c.setLineWidth(1.9)
                self.c.rect(a+wi*l,b+hi*(1-d),wi*(r-l),hi*(d-t),stroke=1,fill=0)
        self.y=top-210
        self.heading("What the comparison found")
        for message in res["reasons"]:
            self.para(message,10,INK,5)
        s=res["signals"]
        self.row("Structure difference", f'{s["hash_distance"]} of 64 bits' if s["hash_distance"] is not None else "Too little detail")
        method = "Exact RGB crop verification" if crop else "Perceptual hash, SIFT and RANSAC"
        self.row("Image engine", method + "   /   " + res["engine"]["version"])
        self.y-=7

    def identifiers(self):
        self.y-=13
        self.heading("Input fingerprints",164)
        self.para("These SHA-256 values identify the exact bytes submitted for review. Pasted text uses UTF-8. A fingerprint cannot establish authorship or a publication date.",9.3,gap=6)
        for item in self.data["inputs"]:
            details = f'{item["name"]}   /   {item["size"]:,} bytes'
            self.ensure(39 + 13.5 * len(list(_lines(self.plain(details), WIDTH, R, 9.5))))
            self.draw(X,self.y,item["role"].upper(),9,B,TEAL)
            self.y-=15
            self.para(details,9.5,INK,gap=1)
            self.draw(X,self.y,item["sha256"],9.1,"Courier",MUTED)
            self.y-=24
        if self.issue:
            self.para("The PDF uses [U+...] for characters outside its font. Check those passages in the original files.",9.5,"#864008")

    def save(self, contents):
        self.overview()
        if self.data["kind"]=="text":
            self.text_evidence()
        else:
            self.image_evidence(contents)
        self.identifiers()
        self.c.save()
        return self.out.getvalue()


def render_pdf(record, contents=None):
    with LOCK:
        return Evidence(record).save(contents)
