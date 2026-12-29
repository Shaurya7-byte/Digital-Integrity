"""Digital Integrity | EDI frontend. Run with py -m streamlit run digital_integrity.py.

URL, text, image and copyright reviews call the local EDI FastAPI server. Optional URL
checks contact GitHub only when you choose the relevant lookup button.
Other tools are session previews. No CSS files or API keys are required.
"""
from base64 import b64encode
import re
import http.client
import json
import math
from datetime import datetime, timezone
from time import monotonic
import os
from hashlib import sha256
from html import escape
from urllib.parse import urlsplit
from uuid import uuid4

from importlib import import_module

st = import_module("streamlit")

st.set_page_config(page_title="Digital Integrity", page_icon=":material/shield:",
                   layout="wide", initial_sidebar_state="auto")

API_PORT = int(os.getenv("EDI_LOCAL_PORT","8000"))
API_PATH = "/api/v1/phishing/analyze"
IMAGE_API_PATH = "/api/v1/images/compare"
MAX_IMAGE_BYTES = 10 * 1024 * 1024
DOCS = ["pdf", "docx", "txt"]
IMAGES = ["png", "jpg", "jpeg", "webp"]
EXAMPLES = {"Official site": "https://www.google.com",
            "Lookalike": "https://g00gle.example/login",
            "Mixed signals": "https://accounts.google.com"}
state = st.session_state
for k, v in {"history": [], "api": "Not checked", "settings": None,
             "total_scans": 0, "prepared": 0, "image_api": "Not checked", "comparisons": 0,
             "text_api": "Not checked", "text_comparisons": 0, "review_api": "Not checked", "reviews": 0}.items():
    state.setdefault(k, v)


def ui(markup):
    """Only pass static markup or HTML-escaped text to this function."""
    # Keep the inline icons portable when Streamlit sanitises SVG markup.
    def embedded_icon(match):
        raw = match.group(0).replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
        encoded = b64encode(raw.encode("utf-8")).decode("ascii")
        return f'<img alt="" src="data:image/svg+xml;base64,{encoded}">'
    st.html(re.sub(r"<svg [^>]*>.*?</svg>", embedded_icon, markup))


ui("""<style>
:root {--pc-ink:#142c40;--pc-muted:#50677b;--pc-teal:#096d66;--pc-line:#dbe4ec}
.stApp, [data-testid="stMain"]{background:#f6f8fb!important;color:var(--pc-ink)!important}
[data-testid="stHeader"]{background:#f6f8fb!important;height:2.7rem!important}
[data-testid="stHeader"] button {color:var(--pc-muted)!important}
[data-testid="stToolbar"]{background:transparent!important}
[data-testid="stMainBlockContainer"]{max-width:1180px;padding:3.5rem 3.5rem 3rem}
[data-testid="stSidebar"]{background:#102b40!important;border-right:none}
[data-testid="stSidebarUserContent"]{padding:1.1rem 1.15rem 1.8rem}
[data-testid="stSidebar"] button,[data-testid="stSidebar"] button [data-testid="stIconMaterial"]{color:#dfecf3!important}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.36rem}
[data-testid="stSidebar"] [data-testid="stPageLink"] a{
    border-radius:9px;padding:.7rem .85rem;color:#d7e5ee!important;font-weight:500}
[data-testid="stSidebar"] [data-testid="stPageLink"] a p{color:inherit!important;font-size:.96rem}
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover{background:#1b415b!important}
[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"],
[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="true"]{
    background:#205067!important;color:white!important;box-shadow:inset 3px 0 #65ddc1}
.pc-brand{display:flex;align-items:center;gap:12px;margin:0 0 1.4rem;color:white;font-size:1.28rem;
font-weight:720;letter-spacing:-.7px}.pc-brand span{color:#81e2ca}
.pc-brand img{width:41px;height:41px}
.pc-group,.pc-label{font-weight:700;letter-spacing:1.65px;font-size:.7rem;text-transform:uppercase}
.pc-group{margin:1.3rem .8rem .45rem;color:#a3bdcd}
.pc-sidefoot{color:#bdd0df;font-size:.84rem;border-top:1px solid #385267;padding:1rem .5rem;margin-top:1.8rem}
.pc-sidefoot strong{display:block;color:#f7fcff;margin-bottom:5px}
.pc-label{color:var(--pc-teal);margin:0 0 .45rem}
.pc-head{margin:0 0 .6rem}
.pc-head h1{font-size:clamp(1.9rem,3vw,2.5rem)!important;color:var(--pc-ink)!important;
             line-height:1.16;letter-spacing:-1.15px;padding:0;margin:0}
.pc-head p,.pc-copy{font-size:.98rem;color:var(--pc-muted);margin:.4rem 0 0;line-height:1.45}
[data-testid="stMain"] :is(h1,h2,h3,h4){color:var(--pc-ink)}
[data-testid="stMain"] h2{font-size:1.26rem;letter-spacing:-.45px;padding:0;margin:0}
[data-testid="stMain"] h3{font-size:1.14rem;letter-spacing:-.25px;padding:0}
[data-testid="stMain"] [data-testid="stWidgetLabel"] p,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
[data-testid="stMain"] [data-testid="stExpander"] summary,
[data-testid="stMain"] [data-testid="stFileUploader"] small,
[data-testid="stMain"] [data-testid="stFileUploader"] span{color:var(--pc-ink)}
[data-testid="stMain"] [data-testid="stCaptionContainer"] p{color:var(--pc-muted)!important}
[data-testid="stMain"] [data-testid="stAlert"] [data-testid="stMarkdownContainer"] p{color:inherit!important}
[data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stMain"] [data-testid="stVerticalBlock"][data-border="true"]{border-color:var(--pc-line)}
[data-testid="stMain"] [data-testid="stVerticalBlock"][class*="st-key-panel_"]{
 background:#fff;border:1px solid var(--pc-line);padding:1.3rem;border-radius:15px;gap:.82rem}
[data-testid="stMain"] [data-testid="stVerticalBlock"][class*="st-key-panel_scan"]{
 background:linear-gradient(110deg,#e3f5f1,#ecf5fb);border:1px solid #c8e6e2;padding:1.55rem;gap:1rem}
.pc-top{display:flex;align-items:center;justify-content:space-between;gap:9px;flex-wrap:wrap}
.pc-scan{display:flex;gap:13px;align-items:center}
.pc-scan h2{font-size:1.38rem!important}
.pc-icon{display:inline-flex;align-items:center;justify-content:center;border-radius:11px;
         width:42px;height:42px;flex:none}
.pc-icon img{height:24px;width:24px}
.pc-small{font-size:.9rem;color:var(--pc-muted);line-height:1.5}
.pc-tool h3{margin:.9rem 0 .4rem}
.pc-tool p{font-size:.93rem;line-height:1.48;color:var(--pc-muted);min-height:3em;margin:0}
.pc-pill{font-size:.76rem;border-radius:30px;padding:4px 10px;background:#eef2f6;
         color:#4b6073;font-weight:600;display:inline-block;white-space:nowrap}
.pc-green{background:#d7f4e9;color:#0b5b4e}.pc-warn{background:#fff0d5;color:#824600}
.pc-row{display:flex;justify-content:space-between;align-items:center;gap:1rem;padding:.7rem 0;
        font-size:.92rem;border-top:1px solid #e5ebef;overflow-wrap:anywhere}
.pc-row:first-child{border-top:0}.pc-row small{color:var(--pc-muted);white-space:nowrap}
.pc-section{margin:.6rem 0 .05rem}
.pc-result{letter-spacing:-.5px;font-size:1.55rem;font-weight:700;margin:.35rem 0}
.pc-quiet{padding:1rem;border:1px dashed #c8d7df;border-radius:10px;color:var(--pc-muted);
          font-size:.92rem;line-height:1.5}
[data-testid="stMain"] :is(input,textarea,[data-baseweb="input"],[data-baseweb="base-input"],
[data-baseweb="textarea"],[data-baseweb="select"]>div,[data-baseweb="select"]>div div){
 color:var(--pc-ink)!important;-webkit-text-fill-color:var(--pc-ink)!important;background:#fff!important;
 caret-color:var(--pc-ink)}
[data-testid="stMain"] :is(input,textarea)::placeholder{color:#607487!important;-webkit-text-fill-color:#607487!important}
[data-testid="stMain"] :is([data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="select"]>div){
 border:1px solid #afc4d0!important;border-radius:9px}
[data-testid="stMain"] :is([data-baseweb="input"],[data-baseweb="textarea"]):focus-within{
 outline:2px solid #178579;outline-offset:1px}
[data-testid="stMain"] [data-baseweb="select"] svg{fill:#324960}
[data-testid="stMain"] [data-testid="stFileUploaderDropzone"]{background:#f3f8fb!important;
 color:var(--pc-ink)!important;border:1px dashed #95b2c5;padding:1.25rem}
[data-testid="stMain"] :is([data-testid="stFileUploaderDropzone"] button,
[data-testid="stBaseButton-secondary"],[data-testid="stPageLink"] a){
 background:white!important;color:#16545c!important;border:1px solid #b6cdd5!important;
 border-radius:9px!important;font-weight:600}
[data-testid="stMain"] button p, [data-testid="stMain"] [data-testid="stPageLink"] a p{
 color:inherit!important;font-weight:600;font-size:.91rem}
[data-testid="stMain"] [data-testid="stPageLink"] a{justify-content:center;padding:.55rem}
[data-testid="stMain"] :is([data-testid="stPageLink"] a,[data-testid="stBaseButton-secondary"]):hover{
 background:#e7f6f2!important;border-color:#128479!important}
[data-testid="stMain"] [data-testid^="stBaseButton-primary"]{background:#096d66!important;
 color:white!important;border-color:#096d66!important;border-radius:9px;padding:.5rem 1.2rem}
[data-testid="stMain"] [data-testid^="stBaseButton-primary"]:hover{background:#065750!important}
[data-testid="stMain"] button:disabled{opacity:.65!important}
[data-testid="stMain"] [data-testid="stExpander"] details{border-color:#cedde6;background:white;color:var(--pc-ink)}
[data-testid="stMain"] [data-testid="stExpander"] summary:hover{background:#e5f4f2}
[data-testid="stMain"] [data-testid="stExpander"] summary svg{fill:#284961}
[data-testid="stMain"] [data-testid="stTextInput"] input{min-height:2.7rem}
[data-testid="stMain"] [data-testid="stForm"]{padding:0;border:0}
[data-testid="stMain"] [data-testid="stPageLink"] a :is(span,p){color:#125762!important}
[data-testid="stSidebar"] [data-testid="stPageLink"] a :is(span,p){color:#ecf5fc!important}
[data-testid="stMain"] [data-testid="stCaptionContainer"] p,
[data-testid="stMain"] .stCaption p,[data-testid="stMain"] .stCaption,
[data-testid="stMain"] [data-testid="stText"] {color:#405870!important;opacity:1!important}
[data-testid="stMain"] .stText *{color:#233f55!important}
[data-testid="stMain"] [data-testid="stVerticalBlock"][class*="st-key-panel_card"]{
height:100%;display:flex;flex-direction:column}
[data-testid="stMain"] [class*="st-key-panel_card"]>[data-testid="stElementContainer"]:last-child{
margin-top:auto}
[data-testid="stMain"] button:disabled{background:#d5e4e8!important;color:#415767!important;
border-color:#d5e4e8!important;opacity:1!important}
[data-testid="stMain"] [data-testid="stRadio"] label:has(input:checked) p{
 color:#06594e!important;font-weight:650}
[data-testid="stMain"] .stCheckbox label:has(input:checked) span{background:#08675f!important}
[data-testid="stMain"] [data-testid="stRadio"] label:has(input:checked)>div:first-child{
 background:#096d66!important}
[data-testid="stMain"] [data-testid="stRadio"] label>div:first-child>div{background:white!important}
[data-testid="stSidebar"] [data-testid="stSidebarHeader"]{height:2.6rem}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding:.3rem .1rem}
[data-testid="stHeader"] [data-testid="stIconMaterial"],
[data-testid="stSidebarCollapsedControl"] *{color:#294c68!important}
[data-testid="stMain"] [data-testid="stText"] *{color:#142c40!important}
[data-testid="stMain"] [data-testid="stCaptionContainer"]{color:#405870!important}
[data-testid="stMain"] [data-testid="stMarkdownContainer"] small{color:#415d6e!important}
[data-testid="stMain"] [data-testid="stFileUploaderFileName"]{color:#163048!important}
.pc-brand{letter-spacing:-.5px;margin-bottom:.85rem}
[data-testid="stSidebar"] [data-testid="stPageLink"] a{padding:.6rem .9rem}
.pc-top,.pc-tool h3,.pc-head h1,.pc-scan h2,.pc-section h2,.pc-quiet,.pc-row,.pc-result{
 color:#142c40!important}
@media(max-width:1050px){[data-testid="stMainBlockContainer"]{padding:3.4rem 1.35rem 2rem}
.pc-tool p{min-height:4.5em}}
@media(max-width:760px){[data-testid="stMainBlockContainer"]{padding:3.6rem 1rem 2rem}
.pc-tool p{min-height:0}.pc-row{flex-wrap:wrap;gap:.4rem}
[data-testid="stMain"] [data-testid="stVerticalBlock"][class*="st-key-panel_"]{padding:1rem}}
.di-outcome{border-radius:11px;padding:1rem 1.15rem;border:1px solid var(--edge);
  background:var(--paper);border-left:4px solid var(--shade)}
.di-outcome .pc-label{color:var(--shade);margin-bottom:.3rem}
.di-outcome h2{font-size:1.4rem!important;line-height:1.3}
.di-message{margin-top:.4rem;color:#293f52;line-height:1.48;font-size:.98rem}
.di-review{--shade:#914c08;--paper:#fff6e8;--edge:#f1dab4}
.di-high{--shade:#a33234;--paper:#fff2f0;--edge:#f3cecb}
.di-low{--shade:#096d66;--paper:#ebf7f4;--edge:#c1e3dc}
.di-ident{display:grid;grid-template-columns:1fr 1fr;gap:1rem;
  padding:.1rem 0 .75rem;border-bottom:1px solid #dbe4ec}
.di-ident span{display:block;font-size:.84rem;color:#50677b;margin-bottom:.15rem}
.di-ident bdi{color:#142c40;font-weight:650;overflow-wrap:anywhere;font-size:1.05rem}
.di-meter{display:grid;grid-template-columns:83px minmax(30px,1fr) 74px;gap:.75rem;
 align-items:center;color:#334e65;font-size:.91rem;margin:.3rem 0}
.di-meter strong{font-variant-numeric:tabular-nums;text-align:right;color:#142c40}
.di-track{position:relative;height:9px;border-radius:6px;background:#e8eef1}
.di-track i{display:block;height:100%;border-radius:6px}
.di-track em{position:absolute;top:-3px;width:2px;height:15px;background:#233f55}
@media(max-width:540px){.di-ident{grid-template-columns:1fr;gap:.6rem}
.di-meter{grid-template-columns:70px minmax(24px,1fr) 62px;gap:.35rem}}
</style>""")

# Each page uses the same heading and spacing.
def heading(title, subtitle, section="Workspace"):
    ui(f'<div class="pc-head"><div class="pc-label">{escape(section)}</div>'
       f'<h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>')


def icon(i):
    colors = [("#096d66","#fff"), ("#e4ecff","#315ab0"), ("#eeeafb","#6e52ac"), ("#fff0df","#9c5a18")]
    paths = [
        '<path d="M12 2L3.5 5.5V11c0 5 3.8 8.6 8.5 11 4.7-2.4 8.5-6 8.5-11V5.5Z"/><path d="m8 11 3 3 5-5"/>',
        '<path d="M5 2h9l5 5v15H5zM14 2v6h5M8 12h8M8 16h6"/>',
        '<rect x="2" y="3" width="20" height="18" rx="3"/><circle cx="8" cy="9" r="2"/><path d="m3 18 5-5 4 4 5-6 5 6"/>',
        '<circle cx="12" cy="12" r="9.5"/><path d="M15 9a4.2 4.2 0 1 0 0 6"/>']
    bg, fg = colors[i]
    return (f'<span class="pc-icon" style="background:{bg}"><svg viewBox="0 0 24 24" '
            f'stroke="{fg}" stroke-width="1.8" fill="none" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{paths[i]}</svg></span>')


def record(action, scan=False, comparison=False, text=False, review=False):
    # Never include filenames, URL parameters, or document contents in history.
    state.history = [(action, datetime.now().strftime("%H:%M"))] + state.history[:9]
    if scan:
        state.total_scans += 1
    elif review:
        state.reviews += 1
    elif text:
        state.text_comparisons += 1
    elif comparison:
        state.comparisons += 1
    else:
        state.prepared += 1


def ask_api(url):
    # The user URL goes into JSON only. No redirects or requests to that URL.
    conn = http.client.HTTPConnection("127.0.0.1", API_PORT, timeout=12)
    try:
        conn.request("POST", API_PATH, body=json.dumps({"url": url}).encode(),
                     headers={"Content-Type":"application/json"})
        response = conn.getresponse()
        if response.status in (400, 422):
            raise ValueError("The API rejected this URL. Check the address and try again.")
        if response.status != 200:
            raise ValueError(f"API returned HTTP {response.status}. Check the local FastAPI service.")
        try:
            data = json.loads(response.read(1_000_000))
            ml = data["ml_prediction"]
            score = float(ml["phishing_score"])
            _,version,threshold,_,_=model_settings(data)
            if (not version.startswith("3.") or not 0 <= threshold <= 1
                    or ml.get("classification") not in ("Legitimate","Phishing")
                    or isinstance(ml["phishing_score"],bool)
                    or (abs(score-threshold)>0.000001 and
                        (score>=threshold) != (ml["classification"]=="Phishing"))):
                raise TypeError
            if (data.get("analysis_status") != "success" or data.get("submitted_url") != url
                    or not 0 <= score <= 1 or not isinstance(ml["classification"], str)
                    or not isinstance(data.get("domain_intelligence"), dict)):
                raise TypeError
        except (KeyError, ValueError, AttributeError, TypeError, OverflowError):
            raise ValueError("Unexpected API response. Check the EDI V3 response fields.") from None
        return data
    finally:
        conn.close()


def valid_url(url):
    try:
        if not (0 < len(url) <= 4096) or "\\" in url or any(
            c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url
        ):
            return False
        fields = urlsplit(url)
        host = fields.hostname or ""
        return (fields.scheme in ("http","https") and bool(host) and "%" not in host
                and fields.port != 0 and not fields.netloc.endswith(":")
                and fields.username is None and fields.password is None)
    except (ValueError, UnicodeError):
        return False


def model_settings(data):
    details = data["model_details"]
    return (details["model_name"], str(details["model_version"]), float(details["threshold"]),
            details["features_used"], details.get("decision_policy"))


def analyse_locally(url):
    # For a link with a path, keep exactly the same scheme, host and port.
    # The second score never replaces the full link's score.
    result = ask_api(url)
    origin = url[:url.index("://")+3] + urlsplit(url).netloc
    result["_origin"] = origin
    result["_base_score"] = None
    if url != origin:
        try:
            base = ask_api(origin)
            if model_settings(result) == model_settings(base):
                result["_base_score"] = float(base["ml_prediction"]["phishing_score"])
        except (OSError, ValueError, http.client.HTTPException):
            pass
    return result


# An independent check is always opt-in. Never connect to a submitted URL.
# Only fixed HTTPS providers. No redirects, cookies, tokens or local Git credentials.
FEED_HOST = "raw.githubusercontent.com"
FEED_PATH = "/openphish/public_feed/main/feed.txt"
REFRESH_AFTER = 12 * 60 * 60


def external_get(host, path, limit, accept):
    allowed = ((host == FEED_HOST and path == FEED_PATH) or
               (host == "api.github.com" and re.fullmatch(
                    r"/repos/[a-zA-Z0-9-]{1,39}/[a-zA-Z0-9_.-]{1,100}", path)
                and path.rsplit("/",1)[1] not in (".", "..")))
    if not allowed:
        raise ValueError("Unsupported request.")
    conn = http.client.HTTPSConnection(host, timeout=8)
    try:
        conn.request("GET", path, headers={"User-Agent":"Digital-Integrity-EDI-Research",
                                           "Accept":accept,"Accept-Encoding":"identity"})
        res = conn.getresponse()
        if res.status != 200:
            return res.status, b""
        if res.length is not None and res.length > limit:
            raise ValueError("Response too large.")
        body = res.read(limit+1)
        if len(body)>limit or res.length not in (None,0):
            raise ValueError("Invalid response length.")
        return 200,body
    finally:
        conn.close()


def git_repo(url):
    # Metadata is for an exact GitHub repository root only. Never infer
    # anything about subpages, files, redirect endpoints or a lookalike host.
    if not valid_url(url):
        return None
    p = urlsplit(url)
    if p.scheme!="https" or p.netloc.lower()!="github.com" or "?" in url or "#" in url:
        return None
    m = re.fullmatch(r"/([a-zA-Z0-9][a-zA-Z0-9-]{0,38})/([a-zA-Z0-9_.-]{1,104})/?",p.path)
    if not m:
        return None
    owner, name = m.groups()
    if name.endswith(".git"):
        name = name[:-4]
    if not name or len(name)>100 or name in {".",".."} or name.endswith(".git"):
        return None
    return owner+"/"+name


def check_repo(url):
    ident = git_repo(url)
    if ident is None:
        return "unavailable"
    try:
        status,body = external_get("api.github.com","/repos/"+ident,512_000,
                                   "application/vnd.github+json")
        if status == 404:
            return "not_found"
        if status != 200:
            return "unavailable"
        meta = json.loads(body)
        if (isinstance(meta,dict) and meta.get("private") is False
                and str(meta.get("full_name","")).lower()==ident.lower()
                and str(meta.get("html_url","")).lower()=="https://github.com/"+ident.lower()):
            return "exists"
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        pass
    return "unavailable"


def fingerprint(url):
    return sha256(url.encode("utf-8")).digest()


def load_feed():
    """Keep only fingerprints for this session. Never display or export feed entries."""
    try:
        status,raw = external_get(FEED_HOST,FEED_PATH,8_000_000,"text/plain")
        if status!=200:
            return None
        rows = [r.strip() for r in raw.decode("utf-8-sig").splitlines() if r.strip()]
        if not rows or not all(r.lower().startswith(("https://","http://")) for r in rows):
            return None
        keys = frozenset(fingerprint(r) for r in rows if valid_url(r))
        if keys:
            return {"keys":keys, "loaded":monotonic(),
                    "at":datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")}
    except (OSError, ValueError, http.client.HTTPException):
        pass
    return None


def feed_result(url):
    feed = state.get("di_feed")
    if not feed:
        return "error" if state.get("di_feed_error") else "off"
    if monotonic()-feed["loaded"]>=REFRESH_AFTER:
        return "expired"
    return "match" if fingerprint(url) in feed["keys"] else "no_match"


def recommendation(data, feed):
    details=data["domain_intelligence"]
    flagged=data["ml_prediction"]["classification"].casefold()=="phishing"
    trusted=details.get("is_trusted_domain") is True
    mimic=any(details.get(k) is True for k in ("potential_brand_impersonation",
               "has_homoglyph_match","has_misleading_subdomain","has_brand_token_match"))
    if feed=="match":
        return ("high","Address listed in the phishing feed",
                "This exact URL appears in the loaded OpenPhish list. Avoid the link and go to the official service directly.")
    if mimic:
        return ("high","Possible brand impersonation",
                "The domain check found a possible imitation. Avoid signing in or downloading files through this link.")
    if flagged and trusted:
        return ("review","Recognised domain · check the page",
                "The model flagged this link. The registered domain is recognised, but the page and its contents are unverified. Confirm the destination before signing in or downloading files.")
    if flagged:
        return ("review","Model warning · verify this link",
                "The URL resembles links the model learned to flag. Avoid sharing sensitive details until you verify the source.")
    if data.get("assessment")!="No Strong Risk Indicators":
        return ("review","Check the domain and page",
                "Some indicators need review. Confirm the destination independently before continuing.")
    return ("low","No strong warning from this scan",
            "The model score is below the alert threshold. The page contents and any redirects have not been inspected.")


def score_plot(data):
    threshold=model_settings(data)[2]
    full=float(data["ml_prediction"]["phishing_score"])
    base=data.get("_base_score")
    rows=[("Full link",full)]
    if base is not None:
        rows.append(("Host only",base))
    markup=""
    for label,value in rows:
        colour="#bf6214" if value>=threshold else "#20746e"
        markup+=(f'<div class="di-meter"><span>{label}</span><div class="di-track">'
                 f'<i style="width:{100*value:.4f}%;background:{colour}"></i>'
                 f'<em style="left:{threshold*100:.4f}%"></em></div><strong>{value:.4f}</strong></div>')
    ui(f'<div class="pc-top"><h3>Model scores</h3><span class="pc-small">Alert threshold {threshold:.2f}</span></div>'
       f'<div style="margin:.6rem 0">{markup}</div>')
    if base is not None:
        if base<threshold<=full:
            message="The score crossed the alert threshold when the rest of the address was included."
        elif full<threshold<=base:
            message="Only the host score crossed the threshold. Check the full address independently."
        else:
            message="Both scores are on the same side of the alert threshold."
        ui(f'<div class="pc-small">{message} The host comparison uses '
           f'<bdi>{escape(data["_origin"])}</bdi> without the path, query or fragment.</div>')
    elif data["submitted_url"]!=data.get("_origin"):
        st.caption("Host comparison unavailable. The full link was still analysed.")
    st.caption("These scores measure model output. They do not give the probability of fraud.")


def show_optional(data,status):
    url=data["submitted_url"]
    ident=git_repo(url)
    if ident:
        st.subheader("Repository identity")
        st.caption("Optional. This sends the owner and repository name to GitHub's public API. Use it for public projects only.")
        if st.button("Check public repository",key="check_repo_"+fingerprint(url).hex()[:16]):
            with st.spinner("Checking repository identity…"):
                data["_repo"]=check_repo(url)
        if data.get("_repo")=="exists":
            ui(f'<div class="pc-quiet">GitHub lists <b>{escape(ident)}</b> as a public repository. '
               'This confirms the name only. The files and links inside remain unverified.</div>')
        elif data.get("_repo")=="not_found":
            st.info("GitHub could not confirm a public repository. It may be private, renamed or unavailable. This does not establish phishing.")
        elif data.get("_repo")=="unavailable":
            st.info("GitHub could not confirm the repository. The model warning is unchanged.")
    st.subheader("Phishing list")
    if status in ("match","no_match"):
        label=("Exact address matched." if status=="match" else
               "No exact match. Missing entries and URL variations are possible.")
        st.caption(f'{label} OpenPhish Community Feed loaded {state.di_feed["at"]}.')
        if st.button("Clear list from this session"):
            state.pop("di_feed",None)
            state.pop("di_feed_error",None)
            st.rerun()
    else:
        if status=="expired":
            st.warning("Your copy is over 12 hours old. Load a new one to run this check.")
        elif status=="error":
            st.warning("List unavailable. No reputation result is available for this URL.")
        else:
            st.caption("Not checked. This optional lookup compares the exact address locally.")
        with st.expander("Use OpenPhish for personal research"):
            st.markdown("The [Community Feed](https://openphish.com/phishing_feeds.html) covers some known phishing links. "
                        "Loading it downloads a public file from GitHub. Your scanned URL stays on this computer. "
                        "The list is used for this session only. A missing match cannot prove safety.")
            st.markdown("By loading it you accept the [OpenPhish terms](https://openphish.com/terms.html). Use only for permitted personal academic research.")
            if st.button("Load OpenPhish list",key="download_community"):
                with st.spinner("Loading list…"):
                    payload=load_feed()
                state.di_feed=payload
                state.di_feed_error=payload is None
                st.rerun()


def show_result(data):
    ml,info=data["ml_prediction"],data["domain_intelligence"]
    url=data["submitted_url"]
    status=feed_result(url)
    tone,title,advice=recommendation(data,status)
    host=urlsplit(url).hostname
    domain=info.get("registered_domain") or "Unavailable"
    with st.container(key="panel_result"):
        ui(f'<div class="di-outcome di-{tone}"><div class="pc-label">Link assessment</div>'
           f'<h2>{escape(title)}</h2><div class="di-message">{escape(advice)}</div></div>')
        ui(f'<div class="di-ident"><div><span>Hostname</span><bdi>{escape(host)}</bdi></div>'
           f'<div><span>Registered domain</span><bdi>{escape(str(domain))}</bdi></div></div>')
        score_plot(data)
        reasons=data.get("domain_warnings") or info.get("detection_reasons") or []
        if isinstance(reasons,list) and reasons and (tone=="high" or info.get("potential_brand_impersonation")):
            for reason in reasons[:3]:
                ui(f'<div class="pc-row">{escape(str(reason))}</div>')
        show_optional(data,status)
        with st.expander("Original V3 prediction and explanation"):
            ui(f'<div class="pc-row">Model label<b>{escape(ml["classification"])}</b></div>'
               f'<div class="pc-row">API assessment<b>{escape(str(data.get("assessment","Unavailable")))}</b></div>')
            if isinstance(reasons,list):
                for reason in reasons[:6]:
                    ui(f'<div class="pc-row">{escape(str(reason))}</div>')
            exp=data.get("explainability")
            if isinstance(exp,dict) and exp.get("additivity_verified") is True:
                st.caption("TreeSHAP contributions in log-odds. Positive values push the score towards phishing.")
                for row in (exp.get("top_contributions") or [])[:5]:
                    try:
                        name=str(row["feature"]).replace("_"," ").capitalize()
                        val=float(row["shap_value"])
                        if math.isfinite(val):
                            ui(f'<div class="pc-row">{escape(name)}<b>{val:+.3f}</b></div>')
                    except (ValueError,TypeError,KeyError):
                        continue
            else:
                st.caption("A verified explanation is unavailable.")


def reset_link():
    state.pop("result",None)
    state.pop("scan_error",None)


def fill_url(url):
    state.scan_input = url
    state.pop("result",None)
    state.pop("scan_error",None)


def scanner():
    with st.container(key="panel_scan"):
        ui(f'<div class="pc-scan">{icon(0)}<div><h2>Check a website</h2>'
           '<div class="pc-copy">Compare the full link and its host without opening the page.</div></div></div>')
        field, action = st.columns([3.6,1],vertical_alignment="center")
        url = field.text_input("Website address",placeholder="https://example.com",key="scan_input",
                               label_visibility="collapsed", on_change=reset_link).strip()
        submit = action.button("Scan URL",type="primary",width="stretch")
        with st.container(horizontal=True,vertical_alignment="center",gap="small"):
            ui('<span class="pc-small">Try an example</span>')
            for title, sample in EXAMPLES.items():
                st.button(title, key="fill_"+title,on_click=fill_url,args=(sample,))
        ui('<div class="pc-small">Use public links only. Leave out passwords, private links and reset tokens.</div>')
    if submit:
        state.pop("result",None)
        state.pop("scan_error",None)
        if not valid_url(url):
            state.scan_error = "Enter a full http:// or https:// URL without spaces or sign-in details."
        else:
            try:
                with st.spinner("Checking with the local EDI model…"):
                    state.result = analyse_locally(url)
                state.api = "Last scan succeeded"
                record("Website checked",scan=True)
            except (OSError,http.client.HTTPException):
                state.api = "Connection failed"
                state.scan_error = (f"Could not reach the local API. Start FastAPI on port {API_PORT} and try again.")
            except ValueError as err:
                state.api = "Last request failed"
                state.scan_error = str(err)
    if state.get("scan_error"):
        st.error(state.scan_error)
    result = state.get("result")
    if result and result["submitted_url"] == url:
        ui(f'<div class="pc-small" style="overflow-wrap:anywhere">Last submitted address &nbsp; <b>{escape(url)}</b></div>')
        show_result(result)


def dashboard():
    heading("Dashboard", "AI-Powered Digital Fraud, Copyright and Plagiarism Detection & Protection System", "Digital Integrity")
    scanner()
    ui('<div class="pc-section"><h2>Document tools</h2></div>')
    cards = [
        ("Text similarity", "Check shared phrases and compare sentence meaning in English.", "Open text tool"),
        ("Image similarity", "Find copies, edits and crops by comparing two images.", "Open image tool"),
        ("Copyright review", "Compare two items and download a PDF with source notes and matching evidence.", "Open review")]
    for i,(col,(title,desc,label)) in enumerate(zip(st.columns(3),cards),1):
        with col, st.container(key=f"panel_card{i}"):
            badge = ('<span class="pc-pill pc-green">Available</span>')
            ui(f'<div class="pc-tool"><div class="pc-top">{icon(i)}{badge}</div>'
               f'<h3>{title}</h3><p>{desc}</p></div>')
            st.page_link(pages[i+1],label=label,width="stretch")
    first, second = st.columns(2)
    with first, st.container(key="panel_recent"):
        ui('<h2>Recent activity</h2>')
        ui(f'<div class="pc-small">This session &nbsp;·&nbsp; URL scans {state.total_scans} &nbsp;·&nbsp; Image comparisons {state.comparisons} &nbsp;·&nbsp; Text comparisons {state.text_comparisons} &nbsp;·&nbsp; Reports {state.reviews} &nbsp;·&nbsp; Saved previews {state.prepared}</div>')
        if not state.history:
            ui('<div class="pc-quiet">Your scans, comparisons and reviews will appear here.</div>')
        else:
            for action, time in state.history:
                ui(f'<div class="pc-row">{escape(action)}<small>{escape(time)}</small></div>')
            if st.button("Clear history"):
                state.history=[]
                state.prepared=state.total_scans=state.comparisons=state.text_comparisons=state.reviews=0
                st.rerun()
    with second, st.container(key="panel_status"):
        ui('<h2>Service status</h2>')
        # Native Streamlit HTML blocks keep tags out of Markdown code blocks.
        services = [("URL scanner",state.api),("Image similarity",state.image_api),("Text similarity",state.text_api),("Copyright review",state.review_api),("Scheduled scans","Unavailable")]
        rows = []
        for label,status in services:
            color = "pc-green" if status.endswith("succeeded") else ("pc-warn" if "failed" in status else "")
            rows.append(f'<div class="pc-row">{label}<span class="pc-pill {color}">{escape(status)}</span></div>')
        ui('<div>'+''.join(rows)+'</div>')

def save_preview(label, ready, message):
    if st.button(label,type="primary",disabled=not ready):
        record(message)
        st.success("Preview recorded for this session. No analysis has run.")


def text_page():
    from text_tool import render_text_page
    render_text_page(API_PORT, ui, heading, record)


def upright_preview(file):
    """Use the comparison engine's display convention for previews and outline boxes."""
    from PIL import Image, ImageOps
    file.seek(0)
    try:
        with Image.open(file, formats=("PNG","JPEG","WEBP")) as source:
            if source.width*source.height > 24_000_000 or min(source.size)<32:
                raise ValueError("Each side must be at least 32 pixels. Maximum size is 24 megapixels.")
            if getattr(source,"is_animated",False):
                raise ValueError("Please choose a still image.")
            oriented = ImageOps.exif_transpose(source).convert("RGBA")
            canvas = Image.new("RGB",oriented.size,"white")
            canvas.paste(oriented,mask=oriented.getchannel("A"))
            canvas.thumbnail((1000,1000))
            return canvas
    finally:
        file.seek(0)


def preview_image(file):
    if file:
        try:
            from PIL import Image
        except ImportError:
            st.error("Image preview requires Pillow.")
            return False
        try:
            st.image(upright_preview(file),width="stretch")
            return True
        except ValueError as error:
            st.warning(str(error))
        except (OSError, EOFError, SyntaxError, Image.DecompressionBombError):
            st.error("Please choose a readable PNG, JPEG or WebP image.")
    return False


def ask_image_api(original, comparison):
    # The backend receives generic multipart filenames.
    boundary = uuid4().hex
    body = b"".join(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{name}"\r\n'
        'Content-Type: application/octet-stream\r\n\r\n'.encode() + content + b"\r\n"
        for name, content in (("original", original), ("comparison", comparison))
    ) + f"--{boundary}--\r\n".encode()
    conn = http.client.HTTPConnection("127.0.0.1", API_PORT, timeout=60)
    try:
        conn.request("POST", IMAGE_API_PATH, body=body,
                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        response = conn.getresponse()
        try:
            data = json.loads(response.read(1_000_000))
            if response.status == 400:
                detail = str(data["detail"])
            elif response.status == 200:
                score = float(data["similarity_score"])
                if (data.get("analysis_status") != "success" or not 0 <= score <= 1
                        or not isinstance(data["verdict"], str)
                        or not isinstance(data["signals"], dict)
                        or not isinstance(data["matched_regions"], dict)):
                    raise TypeError
        except (KeyError, ValueError, AttributeError, TypeError, OverflowError):
            if response.status in (200, 400):
                raise ValueError("Unexpected API response. Check the image comparison service.") from None
        if response.status == 400:
            raise ValueError(detail + ".")
        if response.status == 404:
            raise ValueError("The running API has no image comparison. Restart FastAPI with the updated backend.")
        if response.status != 200:
            raise ValueError(f"API returned HTTP {response.status}. Check the local FastAPI service.")
        return data
    finally:
        conn.close()


def outline_region(file, region):
    """Return the image with the matched area outlined."""
    from PIL import ImageDraw
    image = upright_preview(file)
    box = [min(image.width-1, round(region[0]*image.width)),
           min(image.height-1, round(region[1]*image.height)),
           min(image.width-1, round(region[2]*image.width)),
           min(image.height-1, round(region[3]*image.height))]
    ImageDraw.Draw(image).rectangle(box, outline="#e0533d", width=max(3, max(image.size)//160))
    return image


def show_image_result(data, files):
    signals = data["signals"]
    distance = signals.get("hash_distance")
    details = [
        ("Structure difference", "Too little detail" if distance is None
         else f'{distance} of {signals.get("hash_bits", 64)} bits'),
        ("Matching details", signals.get("keypoint_inliers", 0) if signals.get("keypoints_checked",True) else "Skipped for exact match"),
        ("Colour overlap (information only)", f'{float(signals.get("colour_similarity", 0)):.0%}')]
    with st.container(key="panel_image_result"):
        inconclusive = data["verdict"] == "Inconclusive"
        label = "Manual review" if inconclusive else ("Match found" if data.get("is_match") else "No strong match")
        tone = "pc-warn" if inconclusive or data.get("is_match") else ""
        ui(f'<div class="pc-top"><div class="pc-label">Comparison result</div>'
           f'<span class="pc-pill {tone}">{label}</span></div>')
        if signals.get("exact_crop"):
            st.subheader("Partial match")
            st.success("Exact crop verified. The smaller image occurs inside the larger one.")
        elif inconclusive:
            st.subheader("Inconclusive")
            st.info("There is too little detail to decide. Check the two images manually.")
        else:
            score = float(data["similarity_score"])
            for box, title, value in zip(st.columns(2), ["Verdict", "Match evidence"],
                    [data["verdict"], f"{score:.3f} / 1"]):
                with box:
                    ui(f'<div class="pc-small">{title}</div><div class="pc-result">{escape(str(value))}</div>')
            st.progress(score)
            ui('<div class="pc-small">A score of 0.500 or higher supports a match. '
               'It does not measure the fraction copied or prove plagiarism.</div>')
        for reason in (data.get("reasons") or [])[:6]:
            ui(f'<div class="pc-row">{escape(str(reason))}</div>')
        regions = [data["matched_regions"].get(k) for k in ("original", "comparison")]
        if all(regions) and data["verdict"] != "Identical":
            if signals.get("exact_crop"):
                st.subheader("Matching rectangle")
                st.caption("The boxes mark the full smaller image and one matching position in the larger image.")
            else:
                st.subheader("Approximate matched area")
                st.caption("The boxes surround matched keypoints. They do not trace the exact copied pixels.")
            for col, title, file, region in zip(st.columns(2), ["Original image", "Comparison image"], files, regions):
                with col:
                    st.image(outline_region(file, region), caption=title, width="stretch")
        with st.expander("Technical details"):
            for title, value in details:
                ui(f'<div class="pc-row">{title}<b>{escape(str(value))}</b></div>')
        ui(f'<div class="pc-quiet">{escape(str(data.get("recommendation", "")))}</div>')
        ui('<div class="pc-small">Research prototype. Visual similarity does not establish ownership or infringement.</div>')


def image_page():
    heading("Image similarity","Check whether two images share the same content.", "Document tools")
    with st.container(key="panel_images"):
        ui('<div class="pc-small">Detects copies, resizing, colour edits, flips, rotations and crops. '
           'PNG, JPEG or WebP, up to 10 MB each. Use still images of at least 32 × 32 pixels and at most 24 megapixels. The local service keeps no image archive.</div>')
        files, ready = [], []
        for col,label in zip(st.columns(2),["Original image","Comparison image"]):
            with col:
                file = st.file_uploader(label,type=IMAGES)
                files.append(file)
                small = file is None or file.size <= MAX_IMAGE_BYTES
                if not small:
                    st.warning("Please choose an image of 10 MB or less.")
                ready.append(small and preview_image(file))
        submit = st.button("Compare images",type="primary",disabled=not all(ready))
    key = [sha256(file.getvalue()).hexdigest() for file in files] if all(ready) else None
    if submit:
        state.pop("image_result",None)
        state.pop("image_error",None)
        try:
            with st.spinner("Comparing the images…"):
                state.image_result = (key, ask_image_api(*(file.getvalue() for file in files)))
            state.image_api = "Last comparison succeeded"
            record("Images compared",comparison=True)
        except (OSError,http.client.HTTPException):
            state.image_api = "Connection failed"
            state.image_error = (key, f"Could not reach the local API. Start FastAPI on port {API_PORT} and try again.")
        except ValueError as err:
            state.image_api = "Last request failed"
            state.image_error = (key, str(err))
    # Results disappear as soon as either image changes.
    error, result = state.get("image_error"), state.get("image_result")
    if key and error and error[0] == key:
        st.error(error[1])
    if key and result and result[0] == key:
        show_image_result(result[1], files)


def copyright_page():
    from copyright_tool import render_review
    render_review(API_PORT, ui, heading, record, upright_preview, outline_region)


def monitoring():
    heading("Monitoring","Save your preferences for this session.", "Workspace  /  Preview")
    with st.container(key="panel_monitor"):
        ui('<div class="pc-small">Scheduling and notifications are unavailable. No background scans will run.</div>')
        old = state.settings or {}
        document=st.file_uploader("Document",type=DOCS)
        enabled = st.radio("Request monitoring", ["No", "Yes"], horizontal=True,
                           index=int(old.get("enabled", False))) == "Yes"
        freqs=["Daily","Weekly","Monthly"]
        freq=st.selectbox("Preferred frequency",freqs,index=freqs.index(old.get("frequency","Weekly")))
        notify=st.checkbox("Request notifications",value=old.get("notify",True))
        if st.button("Save preferences",type="primary",disabled=document is None):
            state.settings=dict(enabled=enabled,frequency=freq,notify=notify,document=document.name)
            record("Monitoring preferences saved")
        if state.settings:
            saved=state.settings
            st.subheader("Saved preferences")
            st.text(saved["document"])
            st.caption("Monitoring requested: {} · {} · Notifications requested: {}".format(
                "Yes" if saved["enabled"] else "No",saved["frequency"],"Yes" if saved["notify"] else "No"))


def phishing():
    heading("Phishing detection","Check a public website with your local EDI model.", "Digital safety")
    mode=st.radio("Content type",["Website URL","Email or message · Preview"],horizontal=True)
    if mode=="Website URL":
        scanner()
    else:
        with st.container(key="panel_message"):
            st.caption("The current API only accepts URLs. Use sample text without personal details.")
            msg=st.text_area("Example message",height=140)
            save_preview("Record message preview",bool(msg.strip()),"Message preview prepared")


def guidance():
    heading("Guidance","How to use the tools and understand their limits.", "Help")
    for topic,faq in [
        ("Website safety", [
            ("What does a high score mean?", "The model saw URL patterns associated with phishing. The score does not measure the actual probability of fraud."),
            ("Why compare a link with its host?", "The model checks both addresses. The difference shows how the path, query and fragment together change the score."),
            ("Does a public repository prove safety?", "GitHub can confirm a repository name. Review the author, files and links independently."),
            ("What if the signals disagree?", "Verify the registered domain independently. Avoid entering sensitive information until you know the source."),
            ("Can I scan a password reset link?", "Avoid private links, reset tokens, passwords and one-time codes. Use a public URL instead.")]),
        ("Document review", [
            ("Does matching text prove plagiarism?", "No. Check quotations, references and context before drawing a conclusion."),
            ("What is semantic similarity?", "Two passages can express the same idea with different words."),
            ("What does image similarity tell me?", "Similar visual features can suggest reuse. Ownership and permissions require separate review."),
            ("What does a copyright report show?", "It records evidence from two supplied items and your source notes. Check the source and permission separately. It cannot establish ownership or infringement."),
            ("Which tools work today?", "Website scans, text comparisons, image comparisons and copyright reviews use the local FastAPI service. Monitoring saves preferences only.")])]:
        st.subheader(topic)
        for question,answer in faq:
            with st.expander(question):
                st.write(answer)


# Real Streamlit pages give each tool a URL and reset scrolling on navigation.
links = [
    (dashboard,"Dashboard","dashboard","home"),
    (phishing,"Phishing detection","shield","phishing"),
    (text_page,"Text similarity","description","text"),
    (image_page,"Image similarity","image","images"),
    (copyright_page,"Copyright review","copyright","copyright"),
    (monitoring,"Monitoring","notifications","monitoring"),
    (guidance,"Guidance","help","guidance")]
pages = [st.Page(fn,title=name,icon=f":material/{symbol}:",url_path=path,default=i==0)
         for i,(fn,name,symbol,path) in enumerate(links)]
page=st.navigation(pages,position="hidden")
st.set_page_config(page_title=f"{page.title} · Digital Integrity", page_icon=":material/shield:")
with st.sidebar:
    ui('<div class="pc-brand"><svg viewBox="0 0 42 42" fill="none" aria-hidden="true">'
       '<rect width="42" height="42" rx="12" fill="#82e1c9"/>'
       '<path d="M21 6.5 33 11v8c0 8-6 13-12 16-6-3-12-8-12-16v-8z M15.5 20.5l4 4 7.5-8" stroke="#103147" '
       'stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/></svg>'
       '<div>Digital <span>Integrity</span></div></div>')
    current_idx = next(i for i, p in enumerate(pages) if p.title == page.title)
    ui(f'<style>[data-testid="stSidebar"] [data-testid="stPageLink"] a[href="{pages[current_idx].url_path}"]'
       '{background:#205067!important;box-shadow:inset 3px 0 #65ddc1}</style>')
    for i,p in enumerate(pages):
        if i in (0,2,5):
            ui('<div class="pc-group">'+{0:"Workspace",2:"Document tools",5:"More"}[i]+'</div>')
        st.page_link(p,width="stretch")
    ui('<div class="pc-sidefoot"><strong>EDI research prototype</strong>Fraud detection, copyright review and plagiarism analysis.</div>')
if page.title != state.get("current"):
    for name in ("result","scan_error","scan_input","image_result","image_error","text_result","text_error","text_pair","review_key","review_result","review_error"):
        state.pop(name,None)
    state.current=page.title
page.run()
