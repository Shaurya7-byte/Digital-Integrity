"""Streamlit input, inspection and export for local, pairwise text comparison."""
from hashlib import sha256
from html import escape
from pathlib import Path

import httpx
import streamlit as st

EXAMPLE_LEFT = ("The campus library stores research papers in a digital archive. "
                "Our team tested the search tool with twenty student reports.")
EXAMPLE_RIGHT = ("The campus library stores research papers in a digital archive. "
                 "Only faculty members can approve requests for restricted document access.")
FORMATS = ["pdf", "docx", "txt"]
MAX_FILE = 5 * 1024 * 1024

STYLE = """<style>
.di-cosine{display:flex;align-items:center;flex-wrap:wrap;gap:.8rem 1.5rem;padding:.95rem 1.1rem;background:#f5f3fc;
 border-radius:12px;border:1px solid #dfd9f4;color:#473d69;font-size:.92rem;line-height:1.55}
.di-cosine b{display:block;font-size:1.85rem;line-height:1.2;letter-spacing:-.03em;color:#342466}
.di-cosine .pc-label{color:#5b4b8f}.di-cosine div:last-of-type{flex:1 1 250px}

.di-textscore{display:grid;grid-template-columns:1fr 1fr;gap:1.3rem}
.di-textscore section{padding:.95rem 1.05rem;border-radius:12px;background:#f1f9f7;border:1px solid #c7e7df}
.di-textscore section + section{background:#f3f6fc;border-color:#dae3f4}
.di-textscore span{color:#11645a;font-weight:650;font-size:.88rem}
.di-textscore section + section span{color:#37558d}
.di-textscore b{display:block;font-size:1.94rem;letter-spacing:-.04em;line-height:1.4;color:#142c40}
.di-textscore aside{height:6px;background:#dcebe9;overflow:hidden;border-radius:8px;margin:.3rem 0 .6rem}
.di-textscore i{display:block;height:6px;background:#167668}
.di-textscore section + section i{background:#516eaf}
.di-textscore small{font-size:.88rem;color:#344e65}
.di-textex{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin:.65rem 0 .4rem}
.di-textex article{font-size:.96rem;line-height:1.75;overflow-wrap:anywhere;color:#52687d}
.di-textex header{font-size:.82rem;color:#3f5a70;margin-bottom:.35rem;font-weight:650}
.di-textex mark{color:#12443e;background:#d7f4e9;padding:.07rem 0;box-decoration-break:clone}
.di-textex article+article mark{background:#e1ebff;color:#213c72}
.di-textex.di-lex mark{color:#314760;background:transparent}
@media(max-width:690px){.di-textscore,.di-textex{grid-template-columns:1fr;gap:.6rem}}
</style>"""


def _fill_example(clear=False):
    state = st.session_state
    state.text_left = "" if clear else EXAMPLE_LEFT
    state.text_right = "" if clear else EXAMPLE_RIGHT
    state.pop("text_result", None)
    state.pop("text_error", None)


def _robot_example(negated=False):
    state = st.session_state
    state.text_left = "Our robot uses an ultrasonic sensor to detect obstacles in its path."
    state.text_right = ("Our robot does not use an ultrasonic sensor to detect obstacles in its path."
                        if negated else
                        "The robotic system identifies objects blocking its movement by using high-frequency sound waves.")
    state.semantic_enabled = True
    state.pop("text_result", None)
    state.pop("text_error", None)


def _semantic_result(info, ui):
    if info["status"] == "off":
        st.caption("Semantic comparison was turned off for this result.")
        return
    st.subheader("Semantic similarity")
    for warning in info["warnings"]:
        st.warning(warning)
    if info["status"] == "insufficient":
        st.info("Use one or more English sentences of 5 to 80 words per side. No semantic score was calculated.")
        return
    if not info["pairs"]:
        return
    pair = info["pairs"][0]
    ui('<div class="di-cosine"><div><span class="pc-label">Closest sentence pair</span>'
       f'<b>{pair["cosine"]:.4f}</b></div>'
       '<div>MiniLM cosine · −1 to 1<br>Higher values indicate closer sentence representations. '
       'Even opposite claims can score highly.</div></div>')
    for caution in pair["cautions"]:
        st.warning(caution)
    _evidence(pair, ui, exact=False)
    if pair["same_text"]:
        st.caption("The highest-scoring pair uses the same wording.")
    st.caption(f'{info["document_sentences"]} document and {info["reference_sentences"]} reference sentences analysed. '
               'The closest pair is shown even when unrelated. A cosine score cannot tell you how much was copied.')
    if len(info["pairs"]) > 1:
        with st.expander("More sentence pairs to inspect"):
            for extra in info["pairs"][1:]:
                st.write(f'Cosine {extra["cosine"]:.4f}')
                for caution in extra["cautions"]:
                    st.warning(caution)
                _evidence(extra, ui, exact=False)


def _semantic_export(info):
    output = ["", "SEMANTIC SIMILARITY", info["model"], "Check " + info["status"]]
    output += info["warnings"]
    if info["status"] == "ready":
        output += [f'Sentences analysed · document {info["document_sentences"]} · reference {info["reference_sentences"]}',
                   "Cosine ranges from -1 to 1. The closest available pair can be unrelated. Check for different claims.",
                   "No change to exact phrase counts. This score cannot establish plagiarism."]
    for i, pair in enumerate(info["pairs"], 1):
        output.append(f'Pair {i} · cosine {pair["cosine"]:.4f}')
        output.extend(pair["cautions"])
        for name, label in (("document", "Document"), ("reference", "Reference")):
            data = pair[name]
            output += [f"{label} · {_location(data)}", data["text"]]
    return output


def request_text(port, items, upload, semantic):
    """Only pass generic file names and bytes or the two strings to the local API."""
    base = f"http://127.0.0.1:{port}/api/v1/text"
    with httpx.Client(timeout=60.0, trust_env=False) as client:
        if upload:
            files = {}
            for role, file in zip(("document", "reference"), items):
                extension = Path(file.name).suffix.lower()
                if extension.lstrip(".") not in FORMATS or file.size > MAX_FILE:
                    raise ValueError("Choose a TXT, DOCX or PDF file up to 5 MiB on each side.")
                files[role] = (role + extension, file.getvalue(), "application/octet-stream")
            response = client.post(base + "/compare-files", files=files, data={"semantic": str(semantic).lower()})
        else:
            response = client.post(base + "/compare", json={"document": items[0], "reference": items[1], "semantic": semantic})
    if response.status_code == 404:
        raise ValueError("This backend has no text tool. Start both services with the new launcher.")
    if response.status_code == 400:
        raise ValueError(response.json()["detail"])
    if response.status_code == 422:
        raise ValueError("Both documents are required. Use at most 120,000 characters per document.")
    if response.status_code != 200:
        raise ValueError("The text comparison failed. Check the local server and try a shorter excerpt.")
    data = response.json()
    if data.get("engine") != "word_overlap_v1" or data.get("analysis_status") != "success":
        raise ValueError("Unexpected response from the local text service.")
    if "semantic" not in data:
        raise ValueError("This API is missing semantic comparison. Use the new launcher.")
    return data


def _location(excerpt):
    return f'words {excerpt["start_word"]:,}–{excerpt["end_word"]:,}'


def build_report(data):
    rows = ["DIGITAL INTEGRITY", "Text similarity review", "",
            "Only the two supplied texts were compared.",
            "Matching phrases contain at least five consecutive words after normalization.", ""]
    for key, label in (("document", "Your document"), ("reference", "Reference")):
        row = data[key]
        rows += [label + " (" + row["format"].upper() + ")",
                 f'{row["matched_words"]:,} of {row["word_count"]:,} words covered ({row["coverage_percent"]:.2f}%)', ""]
    rows += [data["interpretation"], "Only the supplied pair is searched. Review claims and citations manually.", ""]
    rows += [w for w in data["warnings"]]
    rows += _semantic_export(data["semantic"])
    for title, key in [("SHARED PHRASES", "passages"), ("SIMILAR WORDING FOR REVIEW", "similar_wording")]:
        rows += ["", title]
        if key == "similar_wording":
            rows += ["Sentence TF-IDF cosine is a separate vocabulary measure. It adds no words to coverage."]
        if not data[key]:
            rows.append("No examples found.")
        for number, pair in enumerate(data[key], 1):
            detail = (f'{pair["word_count"]} words' if key == "passages"
                      else f'TF-IDF cosine {pair["cosine"]:.3f}')
            rows += ["", f"{number}. {detail}"]
            for side, label in (("document", "Document"), ("reference", "Reference")):
                excerpt = pair[side]
                suffix = " (shortened)" if excerpt["shortened"] else ""
                rows += [f"{label} · {_location(excerpt)}{suffix}", excerpt["text"]]
    return "\n".join(rows) + "\n"


def _scores(data, ui):
    content = []
    for key, title in (("document", "Your document"), ("reference", "Reference")):
        row = data[key]
        pct = float(row["coverage_percent"])
        content.append(f'<section><span>{title}</span><b>{pct:.2f}%</b>'
                       f'<aside><i style="width:{pct:.2f}%"></i></aside>'
                       f'<small>{row["matched_words"]:,} of {row["word_count"]:,} words in shared phrases</small></section>')
    ui('<div class="di-textscore">' + "".join(content) + '</div>')


def _evidence(pair, ui, exact=True):
    boxes = []
    for side, label in (("document", "Your document"), ("reference", "Reference")):
        part = pair[side]
        detail = " · shortened" if part["shortened"] else ""
        before, after = (escape(part["before"]), escape(part["after"])) if exact else ("", "")
        boxes.append(f'<article><header>{label} · {_location(part)}{detail}</header>'
                     f'{before}<mark>{escape(part["text"])}</mark>{after}</article>')
    cls = "di-textex" if exact else "di-textex di-lex"
    ui(f'<div class="{cls}">' + "".join(boxes) + "</div>")


def _show_result(data, ui):
    with st.container(key="panel_text_output"):
        if data["same_word_sequence"]:
            title = "Same word sequence"
        elif data["passages"]:
            title = "Shared phrases found"
        else:
            title = "No shared five-word phrase"
        ui(f'<div class="pc-label">Phrase coverage</div><h2>{title}</h2>')
        _scores(data, ui)
        st.caption(data["interpretation"])
        for message in data["warnings"]:
            st.warning(message)
        _semantic_result(data["semantic"], ui)
        if data["passages"]:
            st.subheader("Matching passages")
            st.caption("Highlighted words match in order. Each position counts once, even when examples overlap.")
            for i, pair in enumerate(data["passages"], 1):
                with st.expander(f'Match {i} · {pair["word_count"]:,} words', expanded=(i == 1)):
                    _evidence(pair, ui)
        elif not data["similar_wording"]:
            st.info("Short quotes, paraphrases and translated material may go undetected.")
        if data["similar_wording"]:
            st.subheader("Similar wording to review")
            st.caption("These sentence pairs share vocabulary. Their TF-IDF cosine scores do not add to phrase coverage or establish the same meaning.")
            for i, pair in enumerate(data["similar_wording"], 1):
                with st.expander(f'Pair {i} · cosine {pair["cosine"]:.3f}', expanded=(i == 1)):
                    _evidence(pair, ui, exact=False)
        with st.expander("How is this calculated?"):
            st.write("For meaning, the English MiniLM model converts sentences into 384 numbers. Cosine compares the direction of those vectors. We rank the closest reference for each sentence. The top result and up to three more differently worded pairs are shown. A similar topic can conceal a factual disagreement. Check the actual text.")
            st.write("Semantic review considers the first 100 distinct eligible sentences on each side. Each must have 5 to 80 words and fit 256 model tokens. The model runs locally.")
            st.write("We compare groups of five consecutive words, ignoring case and punctuation. "
                     "Each percentage uses its own document length. A short quote can match all of one document and only a little of the other.")
            st.write("We also check sentences of 6 to 80 words for shared words and adjacent word pairs. "
                     "Up to five pairs with a cosine score of at least 0.50 and no shared five-word phrase are shown. "
                     "Different wording with the same meaning may be missed. Only these two inputs are checked.")
        st.download_button("Download text report", build_report(data).encode("utf-8-sig"),
                           file_name="text-similarity-report.txt", mime="text/plain",
                           key="text_export")
        st.caption("The report contains excerpts. Review them before sharing.")


def render_text_page(port, ui, heading, record):
    state = st.session_state
    ui(STYLE)
    heading("Text similarity", "Compare your writing with one reference and inspect the matching passages.", "Document tools")
    with st.container(key="panel_text"):
        mode = st.radio("Input method", ["Paste text", "Upload files"], horizontal=True, key="text_method")
        upload = mode == "Upload files"
        if upload:
            st.caption("Choose two files, even in different formats. UTF-8 TXT, DOCX or selectable-text PDF up to 40 pages. Maximum 5 MiB per file.")
            items = [col.file_uploader(label, type=FORMATS, key=key)
                     for col, label, key in zip(st.columns(2), ("Your document", "Reference"),
                                                ("text_file_left", "text_file_right"))]
            ready = all(file is not None for file in items)
            if any(file is not None and file.size > MAX_FILE for file in items):
                st.error("Each file must be at most 5 MiB.")
                ready = False
        else:
            actions = st.columns([1.45, 1.6, 1.5, 1.0])
            actions[0].button("Load example", on_click=_fill_example, width="stretch")
            actions[1].button("Robot example", on_click=_robot_example, width="stretch")
            actions[2].button("Try negation", on_click=_robot_example, args=(True,), width="stretch")
            actions[3].button("Clear", on_click=_fill_example, args=(True,), width="stretch")
            items = [col.text_area(label, key=key, max_chars=120000, height=175, placeholder=hint)
                     for col, label, key, hint in zip(st.columns(2), ("Your document", "Reference"),
                     ("text_left", "text_right"), ("Paste the writing to check…", "Paste the source to compare…"))]
            ready = all(value.strip() for value in items)
        st.caption("Use 5 to 20,000 words per side, up to 120,000 characters. The comparison runs locally and searches only these two texts.")
        semantic = st.checkbox("Compare sentence meaning · English", value=True, key="semantic_enabled")
        clicked = st.button("Compare texts", type="primary", disabled=not ready, width="stretch")
    if ready:
        identity = (mode, semantic, *( (Path(item.name).suffix.lower(), sha256(item.getvalue()).digest())
                            if upload else sha256(item.encode()).digest() for item in items))
    else:
        identity = None
    if identity != state.get("text_pair"):
        state.text_pair = identity
        state.pop("text_result", None)
        state.pop("text_error", None)
    if clicked and ready:
        state.pop("text_result", None)
        state.pop("text_error", None)
        try:
            with st.spinner("Comparing your texts locally…"):
                state.text_result = request_text(port, items, upload, semantic)
            state.text_api = "Last comparison succeeded"
            record("Texts compared", text=True)
        except httpx.HTTPError:
            state.text_error = f"Cannot reach the text service on port {port}. Check that the launcher is still running."
            state.text_api = "Connection failed"
        except ValueError as error:
            state.text_error = str(error)
            state.text_api = "Last comparison failed"
    if state.get("text_error"):
        st.error(state.text_error)
    if state.get("text_result"):
        _show_result(state.text_result, ui)
