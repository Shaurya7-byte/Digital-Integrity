"""Local evidence reports for pairs of supplied documents or still images."""
import base64
from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path

import httpx
import streamlit as st

from text_tool import STYLE, _scores, _evidence, _semantic_result

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = {
    "text": ("demo_documents/Robot-Submission.pdf", "demo_documents/Robot-Reference.pdf"),
    "image": ("demo_images/02_crop.png", "demo_images/01_original.png"),
    "small": ("demo_images/05_small_crop.png", "demo_images/01_original.png"),
}
ROLES = ("Submission", "Reference")


def _inputs(kind, method, prefix):
    if method in ("Demo files", "Small crop demo"):
        pair = "small" if method == "Small crop demo" else kind
        paths = [ROOT / name for name in EXAMPLES[pair]]
        st.caption("Two sample files are ready. Choose Upload files to review your own work.")
        for col, label, p in zip(st.columns(2), ROLES, paths):
            col.markdown(f"**{label}**  \n{p.name}")
        try:
            return [(p.name, p.read_bytes()) for p in paths]
        except OSError:
            st.error("The sample files are missing. Extract the complete ZIP or use Upload files.")
            return None
    if method == "Paste text":
        st.caption("Use at least five words per side. English sentences also get a meaning comparison.")
        texts = [col.text_area(label, height=165, max_chars=120000, key=prefix+label)
                 for label, col in zip(ROLES, st.columns(2))]
        if all(text.strip() for text in texts):
            return [(role+".txt", text.encode("utf-8")) for role, text in zip(ROLES, texts)]
        return None
    if kind == "text":
        formats, limit = ["pdf", "docx", "txt"], 5
        st.caption("Selectable-text PDF up to 40 pages, DOCX or UTF-8 TXT. Up to 5 MiB per file.")
    else:
        formats, limit = ["png", "jpg", "jpeg", "webp"], 10
        st.caption("Two still images up to 10 MiB and 24 megapixels each. Use JPEG, PNG or WebP.")
    files = [col.file_uploader(label, type=formats, key=prefix+label)
             for label, col in zip(ROLES, st.columns(2))]
    if any(item is None for item in files):
        return None
    for label, item in zip(ROLES, files):
        if not 0 < item.size <= limit * 1024**2:
            st.error(f"Choose a non-empty file of up to {limit} MiB for {label.lower()}.")
            return None
    return [(item.name, item.getvalue()) for item in files]


def _details(kind, demo, prefix):
    title = "Obstacle detection with sound" if kind == "text" else "Coloured shapes study"
    with st.expander("Source details (optional)"):
        st.caption("These details appear in the PDF as your notes. The app does not open the link or verify permissions.")
        a, b = st.columns(2)
        source = a.text_input("Reference title", title if demo else "", max_chars=140, key=prefix+"title")
        author = b.text_input("Credited creator", "EDI demo team" if demo else "", max_chars=100, key=prefix+"creator")
        link = st.text_input("Public source link", placeholder="https://example.org/work", max_chars=300,
                             key=prefix+"url", help="Omit passwords, query parameters, tokens and fragments.")
        a, b = st.columns(2)
        credit = a.selectbox("Attribution", ["Not checked", "Credit visible", "Credit not found"], key=prefix+"credit")
        permission = b.selectbox("Permission record", ["Unknown", "Permission reported", "Licence reported",
                                                       "No record supplied"], key=prefix+"permission")
        notes = st.text_area("Reviewer notes", "Synthetic material for a classroom demonstration." if demo else "",
                             max_chars=500, height=90, key=prefix+"notes")
    return dict(title=source, creator=author, url=link, credit=credit, permission=permission, notes=notes)


def _request(port, kind, items, details):
    files = {role.lower(): (name, content, "application/octet-stream")
             for role, (name, content) in zip(ROLES, items)}
    with httpx.Client(timeout=90, trust_env=False) as client:
        res = client.post(f"http://127.0.0.1:{port}/api/v1/copyright/review",
                          data={"kind": kind, "source_details": details}, files=files)
    if res.status_code != 200:
        if res.status_code == 400:
            msg = res.json().get("detail")
            if isinstance(msg, str):
                raise ValueError(msg)
        raise ValueError("Review failed. Check both inputs and confirm the review backend is running.")
    try:
        bundle = res.json()
        record = bundle["record"]
        pdf = base64.b64decode(bundle["pdf_base64"], validate=True)
        fingerprints = [item["sha256"] for item in record["inputs"]]
        if (not pdf.startswith(b"%PDF-") or record["kind"] != kind
                or fingerprints != [sha256(data).hexdigest() for _, data in items]):
            raise ValueError
        return record, pdf
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError("The report could not be verified. Please create it again.") from exc


def _show_result(result, items, ui, preview, outline):
    record, pdf = result
    data = record["comparison"]
    with st.container(key="panel_review_result"):
        ui('<div class="pc-top"><div class="pc-label">Evidence report</div>'
           f'<span class="pc-pill">Review {escape(record["review_id"])}</span></div>'
           f'<h2>{escape(record["summary"])}</h2>')
        st.download_button("Download evidence PDF", data=pdf,
                           file_name=f'Digital-Integrity-{record["review_id"]}.pdf',
                           mime="application/pdf", type="primary", on_click="ignore")
        st.caption("The PDF includes both file names, excerpts or previews, and your source notes. Review it before sharing.")
        if record["kind"] == "text":
            _scores(data, ui)
            st.caption(data["interpretation"])
            for message in data["warnings"]:
                st.warning(message)
            if data["passages"]:
                st.subheader("Shared wording")
                _evidence(data["passages"][0], ui)
                if data["passage_count"] > 1:
                    st.caption("First passage shown. The report includes up to three matches.")
            with st.expander("Sentence comparison"):
                _semantic_result(data["semantic"], ui)
        else:
            exact = data["signals"].get("exact_crop")
            if exact:
                st.success("Exact crop verified. The smaller image occurs inside the larger one.")
            elif data["verdict"] != "Inconclusive":
                st.metric("Match evidence", f'{data["similarity_score"]:.3f} / 1')
            for reason in data["reasons"]:
                st.write(reason)
            regions = data["matched_regions"]
            for col, role, key, item in zip(st.columns(2), ROLES, ("original", "comparison"), items):
                f = BytesIO(item[1])
                image = outline(f, regions[key]) if regions.get(key) else preview(f)
                col.image(image, caption=role, width="stretch")
            if exact:
                st.caption("The boxes show one exact match in the displayed pixels. A shared image can have several sources.")
            elif any(regions.values()):
                st.caption("Boxes show approximate matching regions. They do not measure the fraction copied.")
        st.subheader("What to check next")
        for i, check in enumerate(record["next_checks"], 1):
            ui(f'<div class="pc-row">{i}. {escape(check)}</div>')
        st.info(record["limitations"])


def render_review(port, ui, heading, record, preview, outline):
    state = st.session_state
    ui(STYLE)
    heading("Copyright review", "Compare two items, document the source and download evidence for a human review.",
            "Document tools")
    with st.container(key="panel_copyright"):
        kind = st.radio("Material type", ["Text", "Image"], horizontal=True, key="review_kind").lower()
        methods = ["Demo files", "Upload files"] + (["Paste text"] if kind == "text" else ["Small crop demo"])
        method = st.radio("Input method", methods, horizontal=True, key="review_method_"+kind)
        prefix = "review_"+kind+"_"+method.replace(" ", "_")+"_"
        items = _inputs(kind, method, prefix)
        details = json.dumps(_details(kind, method in ("Demo files", "Small crop demo"), prefix), ensure_ascii=False)
        st.caption("Local comparison only. Use files you are authorised to review. No web search is performed.")
        key = (prefix, sha256(details.encode()).hexdigest(),
               tuple((name, sha256(raw).hexdigest()) for name, raw in (items or [])))
        if key != state.get("review_key"):
            state.pop("review_result", None)
            state.pop("review_error", None)
            state.review_key = key
        if st.button("Create review", type="primary", width="stretch", disabled=not items):
            state.pop("review_result", None)
            state.pop("review_error", None)
            try:
                with st.spinner("Comparing the two items and preparing the PDF..."):
                    state.review_result = _request(port, kind, items, details)
                state.review_api = "Last review succeeded"
                record("Copyright review created", review=True)
            except httpx.HTTPError:
                state.review_api = "Connection failed"
                state.review_error = f"Check the local API on port {port} and try again."
            except ValueError as error:
                state.review_api = "Last review failed"
                state.review_error = str(error)
    if state.get("review_error"):
        st.error(state.review_error)
    if state.get("review_result") and items:
        _show_result(state.review_result, items, ui, preview, outline)
