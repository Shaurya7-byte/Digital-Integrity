"""Digital Integrity | EDI frontend. Run with py -m streamlit run digital_integrity.py.

The only service call is an explicit URL scan to the local EDI FastAPI server.
Other tools are session previews. No CSS files or API keys are required.
"""
from base64 import b64encode
import re
import http.client
import json
import math
from datetime import datetime
from html import escape
from urllib.parse import urlsplit

from importlib import import_module

st = import_module("streamlit")

st.set_page_config(page_title="Digital Integrity", page_icon=":material/shield:",
                   layout="wide", initial_sidebar_state="auto")

API_PORT = 8000
API_PATH = "/api/v1/phishing/analyze"
DOCS = ["pdf", "docx", "txt"]
IMAGES = ["png", "jpg", "jpeg", "webp"]
EXAMPLES = {"Official site": "https://www.google.com",
            "Lookalike": "https://g00gle.example/login",
            "Mixed signals": "https://accounts.google.com"}
state = st.session_state
for k, v in {"history": [], "api": "Not checked", "settings": None,
             "total_scans": 0, "prepared": 0}.items():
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


def record(action, scan=False):
    # Never include filenames, URL parameters, or document contents in history.
    state.history = [(action, datetime.now().strftime("%H:%M"))] + state.history[:9]
    if scan:
        state.total_scans += 1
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
        fields = urlsplit(url)
        return (0 < len(url) <= 4096 and fields.scheme in ("http","https")
                and bool(fields.hostname) and fields.port != 0 and fields.username is None
                and fields.password is None and not any(c.isspace() or ord(c)<32 for c in url))
    except ValueError:
        return False


def show_result(data):
    ml, info = data["ml_prediction"], data["domain_intelligence"]
    verdict = str(ml["classification"])
    desc = str(data.get("assessment") or "Review the model and domain signals separately.")
    with st.container(key="panel_result"):
        ui(f'<div class="pc-label">Scan result</div><h2>{escape(desc)}</h2>')
        cols = st.columns([1,1,1.3])
        for box, title, value in zip(cols, ["Model label", "Model score", "Registered domain"],
                [verdict, f'{float(ml["phishing_score"]):.3f}', info.get("registered_domain") or "Unknown"]):
            with box:
                ui(f'<div class="pc-small">{title}</div><div class="pc-result" style="overflow-wrap:anywhere">{escape(str(value))}</div>')
        ui('<div class="pc-small">The score shows how strongly the model flags this URL. It is not a verified probability of fraud.</div>')
        if info.get("is_trusted_domain") and verdict.lower()=="phishing":
            st.warning("The model flagged a recognised domain. Review the link independently.")
        reasons = data.get("domain_warnings") or info.get("detection_reasons") or []
        if isinstance(reasons,list) and reasons:
            st.subheader("Domain checks")
            for reason in reasons[:6]:
                ui(f'<div class="pc-row">{escape(str(reason))}</div>')
        if data.get("recommendation"):
            ui(f'<div class="pc-quiet">{escape(str(data["recommendation"]))}</div>')
        exp = data.get("explainability")
        if isinstance(exp,dict) and exp.get("additivity_verified") is True:
            with st.expander("Why did the model give this score?"):
                ui('<div class="pc-small">TreeSHAP contributions in log-odds. Positive values push the score towards phishing.</div>')
                for row in (exp.get("top_contributions") or [])[:5]:
                    try:
                        name = str(row["feature"]).replace("_"," ").capitalize()
                        val = float(row["shap_value"])
                        if math.isfinite(val):
                            ui(f'<div class="pc-row">{escape(name)}<b>{val:+.3f}</b></div>')
                    except (ValueError,TypeError,KeyError):
                        continue
        ui('<div class="pc-small">Research prototype. A scan cannot guarantee that a website is safe.</div>')


def fill_url(url):
    state.scan_input = url
    state.pop("result",None)
    state.pop("scan_error",None)


def scanner():
    with st.container(key="panel_scan"):
        ui(f'<div class="pc-scan">{icon(0)}<div><h2>Check a website</h2>'
           '<div class="pc-copy">Look for phishing signals without opening the link.</div></div></div>')
        with st.form("scan_url",border=False):
            field, action = st.columns([3.6,1],vertical_alignment="center")
            url = field.text_input("Website address",placeholder="https://example.com",key="scan_input",
                                   label_visibility="collapsed").strip()
            submit = action.form_submit_button("Scan URL",type="primary",width="stretch")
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
                    state.result = ask_api(url)
                state.api = "Last scan succeeded"
                record("Website checked",scan=True)
            except (OSError,http.client.HTTPException):
                state.api = "Connection failed"
                state.scan_error = ("Could not reach the local API. Start FastAPI on port 8000 and try again.")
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
        ("Text similarity", "Choose a paper and a reference document to compare.", "Open text tool"),
        ("Image similarity", "Preview two images side by side before comparison.", "Open image tool"),
        ("Copyright review", "Prepare text or an image for a content reuse review.", "Open review")]
    for i,(col,(title,desc,label)) in enumerate(zip(st.columns(3),cards),1):
        with col, st.container(key=f"panel_card{i}"):
            ui(f'<div class="pc-tool"><div class="pc-top">{icon(i)}<span class="pc-pill">Preview</span></div>'
               f'<h3>{title}</h3><p>{desc}</p></div>')
            st.page_link(pages[i+1],label=label,width="stretch")
    first, second = st.columns(2)
    with first, st.container(key="panel_recent"):
        ui('<h2>Recent activity</h2>')
        ui(f'<div class="pc-small">This session &nbsp;·&nbsp; URL scans {state.total_scans} &nbsp;·&nbsp; Saved previews {state.prepared}</div>')
        if not state.history:
            ui('<div class="pc-quiet">Your scans and saved previews will appear here.</div>')
        else:
            for action, time in state.history:
                ui(f'<div class="pc-row">{escape(action)}<small>{escape(time)}</small></div>')
            if st.button("Clear history"):
                state.history=[]
                state.prepared=state.total_scans=0
                st.rerun()
    with second, st.container(key="panel_status"):
        ui('<h2>Service status</h2>')
        # Native Streamlit HTML blocks keep tags out of Markdown code blocks.
        services = [("URL scanner",state.api),("Document tools","Preview"),("Scheduled scans","Unavailable")]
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
    heading("Text similarity","Choose the documents you want to compare.", "Document tools  /  Preview")
    with st.container(key="panel_text"):
        ui('<div class="pc-small">File selection only. Matching, source search and reports are unavailable.</div>')
        mode=st.selectbox("Comparison method",["Uploaded reference document","Connected sources","Both methods"])
        document=st.file_uploader("Your document",type=DOCS)
        reference=None
        if mode!="Connected sources":
            reference=st.file_uploader("Reference document",type=DOCS)
        if mode!="Uploaded reference document":
            st.caption("Connected sources require a searchable database.")
        save_preview("Record text preview",bool(document and (mode=="Connected sources" or reference)),
                     "Text comparison prepared")


def preview_image(file):
    if file:
        try:
            from importlib import import_module
            Image = import_module("PIL.Image")
        except ImportError:
            st.error("Image preview is unavailable because Pillow is not installed.")
            file.seek(0)
            return False
        try:
            with Image.open(file) as im:
                if im.width * im.height > 24_000_000:
                    st.warning("Please choose a smaller image.")
                    return False
                st.image(im.copy(),width="stretch")
            return True
        except (OSError,ValueError,Image.DecompressionBombError):
            st.error("This file could not be read as an image.")
        finally:
            file.seek(0)
    return False


def image_page():
    heading("Image similarity","Preview two images side by side.", "Document tools  /  Preview")
    with st.container(key="panel_images"):
        ui('<div class="pc-small">Image matching is unavailable. No similarity score will be generated.</div>')
        images=[]
        for col,label in zip(st.columns(2),["Original image","Comparison image"]):
            with col:
                images.append(preview_image(st.file_uploader(label,type=IMAGES)))
        save_preview("Record image preview",all(images),"Image comparison prepared")


def copyright_page():
    heading("Copyright review","Select the material you want to review.", "Document tools  /  Preview")
    with st.container(key="panel_copyright"):
        kind=st.radio("Material type",["Text","Image"],horizontal=True)
        if kind=="Text":
            ready=bool(st.text_area("Content to review",height=160).strip())
            st.file_uploader("Reference document (optional)",type=DOCS)
        else:
            ready=preview_image(st.file_uploader("Image for review",type=IMAGES))
        st.caption("This preview cannot establish ownership, permission or infringement.")
        save_preview("Record review preview",ready,"Copyright review prepared")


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
            ("What if the signals disagree?", "Verify the registered domain independently. Avoid entering sensitive information until you know the source."),
            ("Can I scan a password reset link?", "Avoid private links, reset tokens, passwords and one-time codes. Use a public URL instead.")]),
        ("Document review", [
            ("Does matching text prove plagiarism?", "No. Check quotations, references and context before drawing a conclusion."),
            ("What is semantic similarity?", "Two passages can express the same idea with different words."),
            ("What does image similarity tell me?", "Similar visual features can suggest reuse. Ownership and permissions require separate review."),
            ("Which tools work today?", "Website scans require the local FastAPI service. Document tools support previews. Monitoring saves preferences only.")])]:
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
    for name in ("result","scan_error","scan_input"):
        state.pop(name,None)
    state.current=page.title
page.run()
