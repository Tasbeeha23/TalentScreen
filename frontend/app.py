"""Streamlit dashboard for the AI Resume Screener FastAPI service."""

from __future__ import annotations

import os
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from frontend.api_client import ApiError, safe_api_base_url, get_history, get_report, screen_resumes
from frontend.helpers import redact_contact_details, upload_validation


st.set_page_config(page_title="TalentScreen | Resume Intelligence", page_icon="◆", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
:root {
  color-scheme: light;
  --ink: #172B4D;
  --muted: #52627A;
  --line: #D7DEEA;
  --blue: #315EEA;
  --red: #D64052;
  --surface: #FFFFFF;
  --page: #F5F7FC;
  --soft: #E8EDF5;
}
html, body { color-scheme: light; }
[data-testid="stAppViewContainer"], [data-testid="stMain"] { background: var(--page); color: var(--ink); }
[data-testid="stSidebar"] { background: var(--surface); border-right: 1px solid var(--line); }
[data-testid="stSidebar"] * { color: var(--ink); }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color: var(--muted); }
[data-testid="stMarkdownContainer"] h1, [data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3, [data-testid="stMarkdownContainer"] h4,
[data-testid="stMarkdownContainer"] h5, [data-testid="stMarkdownContainer"] h6,
[data-testid="stTitle"] { color: var(--ink); font-family: Manrope, sans-serif; letter-spacing: -.035em; }
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li,
[data-testid="stWidgetLabel"], [data-testid="stCaptionContainer"],
[data-testid="stHelp"], [data-testid="stRadio"] label { color: var(--ink); }
[data-testid="stCaptionContainer"], [data-testid="stHelp"] { color: var(--muted); }
.brand { font: 800 20px Manrope, sans-serif; color: var(--ink); padding: 10px 0 30px; }
.brand span { color: var(--blue); }
.eyebrow { color: var(--blue); font-weight: 700; font-size: 12px; letter-spacing: .12em; text-transform: uppercase; }
.hero { background: linear-gradient(120deg, #142B57, #315EEA); color: #FFFFFF; border-radius: 18px; padding: 30px 34px; margin: 10px 0 24px; }
.hero h1 { color: #FFFFFF; margin: 5px 0; }
.hero p { color: #E5ECFF; margin: 0; }
.metric { background: var(--surface); border: 1px solid var(--line); border-radius: 14px; padding: 18px 20px; min-height: 100px; }
.metric-label { color: var(--muted); font-size: 13px; }
.metric-value { color: var(--ink); font: 700 25px Manrope, sans-serif; margin-top: 5px; }
.pill { display: inline-block; background: #E8EDF5; color: #2449C5; padding: 4px 10px; border-radius: 99px; font-size: 12px; margin: 3px 4px 3px 0; }
.subtle { color: var(--muted); font-size: 13px; }
[data-testid="stMetric"] { background: var(--surface); border: 1px solid var(--line); border-radius: 14px; padding: 15px; }
[data-testid="stMetric"] label, [data-testid="stMetricLabel"] { color: var(--muted); }
/* BaseWeb controls used by Streamlit's text, number, select and upload widgets. */
[data-testid="stTextInput"] [data-baseweb="input"],
[data-testid="stNumberInput"] [data-baseweb="input"],
[data-testid="stTextArea"] [data-baseweb="textarea"],
[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stMultiSelect"] [data-baseweb="select"] > div,
[data-testid="stDateInput"] [data-baseweb="input"] {
  background: #FFFFFF !important; color: var(--ink) !important; border-color: var(--line) !important;
}
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea, [data-testid="stDateInput"] input,
[data-testid="stSelectbox"] [role="combobox"], [data-testid="stMultiSelect"] [role="combobox"] {
  background: #FFFFFF !important; color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important;
}
[data-testid="stTextInput"] input::placeholder, [data-testid="stTextArea"] textarea::placeholder,
[data-testid="stNumberInput"] input::placeholder { color: var(--muted) !important; opacity: 1 !important; -webkit-text-fill-color: var(--muted) !important; }
[data-testid="stFileUploader"] section { background: #FFFFFF; border: 1px dashed var(--line); }
[data-testid="stFileUploader"] section, [data-testid="stFileUploader"] section * { color: var(--ink); }
[data-testid="stFileUploader"] small { color: var(--muted) !important; }
[data-testid="stAlert"] { border: 1px solid var(--line); border-radius: 10px; }
[data-testid="stAlert"] [data-testid="stMarkdownContainer"],
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] p { color: var(--ink) !important; }
[data-testid="stAlert"] [data-testid="stAlertContentSuccess"] { background: #E8F5EE; color: #155B3B; }
[data-testid="stAlert"] [data-testid="stAlertContentWarning"] { background: #FFF4D6; color: #684700; }
[data-testid="stAlert"] [data-testid="stAlertContentError"] { background: #FCE8E8; color: #8A2430; }
[data-testid="stAlert"] [data-testid="stAlertContentInfo"] { background: #E8F0FF; color: #193B8F; }
[data-testid="stAlert"] svg { color: currentColor; }
[data-testid="stExpander"] { border-color: var(--line); }
[data-testid="stExpander"] summary { color: var(--ink); }
[data-testid="stRadio"] [role="radiogroup"] label { color: var(--ink); }
[data-testid="stButton"] button, [data-testid="stFormSubmitButton"] button { border-radius: 9px; font-weight: 700; }
[data-testid="stButton"] button[kind="primary"], [data-testid="stFormSubmitButton"] button[kind="primary"] { background: var(--red); border-color: var(--red); color: #FFFFFF; }
[data-testid="stButton"] button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] button[kind="primary"]:hover { background: #B92E40; border-color: #B92E40; color: #FFFFFF; }
@media (max-width: 700px) {
  .hero { padding: 24px 20px; }
  .metric { padding: 16px; }
}
</style>
""", unsafe_allow_html=True)


def _score_color(score: float) -> str:
    return "#12805c" if score >= 75 else ("#d18b16" if score >= 55 else "#c04a50")


def _score_chart(candidates: list[dict]) -> go.Figure:
    ordered = sorted(candidates, key=lambda item: item.get("rank", 999))
    names = [item.get("candidate", {}).get("name") or "Candidate" for item in ordered]
    scores = [item.get("score", {}).get("overall_score", 0) for item in ordered]
    fig = go.Figure(go.Bar(x=scores, y=names, orientation="h", marker_color=[_score_color(s) for s in scores], text=[f"{s:.0f}%" for s in scores], textposition="outside", hovertemplate="%{y}<br>Match: %{x:.1f}%<extra></extra>"))
    fig.update_layout(height=max(190, len(ordered) * 47), margin=dict(l=4, r=38, t=5, b=5), xaxis=dict(range=[0, 110], showgrid=False, zeroline=False, showticklabels=False), yaxis=dict(autorange="reversed", showgrid=False), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#172b4d"))
    return fig


def _candidate_card(report: dict) -> None:
    candidate, score, extracted = report.get("candidate", {}), report.get("score", {}), report.get("extracted", {})
    name, pct = candidate.get("name") or "Unnamed candidate", score.get("overall_score", 0)
    with st.expander(f"#{report.get('rank', '—')}  ·  {name}  ·  {pct:.0f}% match"):
        left, right = st.columns([3, 2])
        with left:
            st.markdown(f"**{candidate.get('current_title') or 'Role not specified'}**" + (f" · {candidate['location']}" if candidate.get("location") else ""))
            facts = [f"{candidate['years_experience']:g} years experience" for _ in [0] if candidate.get("years_experience") is not None]
            if facts:
                st.caption("  ·  ".join(facts))
            if candidate.get("summary"):
                st.write(candidate["summary"])
            st.markdown("**Relevant skills**")
            skills = extracted.get("relevant_skills", [])
            st.markdown(" ".join(f'<span class="pill">{s}</span>' for s in skills) if skills else "_No relevant skills evidenced._", unsafe_allow_html=True)
            st.markdown("**Additional skills**")
            additional = extracted.get("additional_skills", [])
            st.markdown(" ".join(f'<span class="pill">{s}</span>' for s in additional) if additional else "_None identified._", unsafe_allow_html=True)
        with right:
            st.markdown("**Score breakdown**")
            columns = st.columns(2)
            for index, (label, key) in enumerate([("Skills", "skills_score"), ("Experience", "experience_score"), ("Education", "education_score"), ("Required", "required_qualifications_score"), ("Preferred", "preferred_qualifications_score")]):
                columns[index % 2].metric(label, f"{score.get(key, 0):.0f}%")
        st.divider()
        required_matches = report.get("required_skill_matches", [])
        if required_matches:
            st.markdown("**Required skills assessment**")
            for item in required_matches:
                label = item.get("status", "Missing")
                text = f"**{item.get('skill', 'Required skill')}** — {label}"
                if item.get("evidence"):
                    text += f" · Resume evidence: “{item['evidence']}”"
                st.markdown(text)
        strengths, gaps = st.columns(2)
        with strengths:
            st.markdown("**Strengths & evidence**")
            for item in report.get("strengths") or score.get("matched_requirements") or score.get("evidence", []):
                st.markdown(f"✓ {item}")
        with gaps:
            st.markdown("**Gaps & missing qualifications**")
            for item in report.get("gaps") or score.get("missing_requirements", []):
                st.markdown(f"· {item}")
        if score.get("evidence"):
            with st.expander("Evaluation evidence"):
                for evidence in score["evidence"]:
                    st.markdown(f"· {evidence}")
        for item in extracted.get("relevant_experience", []):
            heading = " · ".join(filter(None, [item.get("title"), item.get("organization")])) or "Experience"
            st.markdown(f"**{heading}**" + (f" — {item['duration_months']} months" if item.get("duration_months") is not None else ""))
            if item.get("achievements"):
                st.caption("; ".join(item["achievements"]))
        if extracted.get("certifications"):
            st.caption("Certifications: " + ", ".join(extracted["certifications"]))


def _show_result(payload: dict, failures: list[dict] | None = None) -> None:
    payload = redact_contact_details(payload)
    result = payload.get("result", payload)
    candidates = result.get("candidates", [])
    failures = failures if failures is not None else payload.get("failures", [])
    scores = [item.get("score", {}).get("overall_score", 0) for item in candidates]
    average, top = (sum(scores) / len(scores), max(scores)) if scores else (0, 0)
    st.markdown("### Screening results")
    columns = st.columns(4)
    for column, label, value in zip(columns, ["Successful candidates", "Failed uploads", "Average match", "Top match"], [len(candidates), len(failures), f"{average:.0f}%", f"{top:.0f}%"]):
        with column:
            st.markdown(f'<div class="metric"><div class="metric-label">{label}</div><div class="metric-value">{value}</div></div>', unsafe_allow_html=True)
    if candidates:
        st.markdown("#### Candidate ranking")
        chart, summary = st.columns([1.2, 1])
        with chart:
            st.plotly_chart(_score_chart(candidates), use_container_width=True, config={"displayModeBar": False})
        with summary:
            st.markdown("**Top candidates**")
            for report in sorted(candidates, key=lambda item: item.get("rank", 999))[:3]:
                person, value = report.get("candidate", {}), report.get("score", {}).get("overall_score", 0)
                st.markdown(f"**#{report.get('rank')} {person.get('name') or 'Unnamed candidate'}**  \n{person.get('current_title') or 'Role not specified'} · **{value:.0f}%**")
        st.markdown("#### Candidate reports")
        for report in sorted(candidates, key=lambda item: item.get("rank", 999)):
            _candidate_card(report)
    else:
        st.info("No candidates were successfully screened in this batch.")
    if failures:
        st.markdown("#### Uploads that could not be screened")
        st.caption("These files failed validation or evaluation and are not included in candidate rankings.")
        for failure in failures:
            reason = failure.get("error", "screening_failed").replace("_", " ").capitalize()
            st.error(f"{failure.get('filename', 'Uploaded file')} · {reason}")


def _load_history_report(screening_id: str) -> None:
    try:
        st.session_state.current_report = get_report(screening_id)
        st.session_state.current_failures = []
        st.session_state.pending_page = "Results"
    except ApiError as exc:
        st.error(str(exc))


def _go_to_screening() -> None:
    st.session_state.page = "Screen resumes"


# Apply deferred navigation before the radio widget with key="page" is created.
if pending_page := st.session_state.pop("pending_page", None):
    st.session_state.page = pending_page


st.sidebar.markdown('<div class="brand">◆ <span>Talent</span>Screen</div>', unsafe_allow_html=True)
page = st.sidebar.radio("Workspace", ["Home", "Screen resumes", "Results", "Screening history"], label_visibility="collapsed", key="page")
st.sidebar.markdown("---")
st.sidebar.caption("CONNECTED BACKEND")
st.sidebar.code(safe_api_base_url(), language=None)
st.sidebar.caption("Candidate information is retrieved from the screening service. Resume text is never shown here.")

if page == "Home":
    st.markdown('<div class="hero"><div class="eyebrow" style="color:#b9ccff">Recruitment intelligence</div><h1>Make every shortlist more considered.</h1><p>Compare candidate qualifications against your role requirements with clear, evidence-based screening reports.</p></div>', unsafe_allow_html=True)
    st.markdown("### Your screening workspace")
    first, second, third = st.columns(3)
    with first:
        st.markdown("<div class='metric'><div class='metric-label'>01 · SCREEN</div><div class='metric-value'>Assess resumes</div><p class='subtle'>Submit a role brief and a batch of PDF or DOCX resumes.</p></div>", unsafe_allow_html=True)
        st.button("Start a screening →", type="primary", use_container_width=True, on_click=_go_to_screening)
    with second:
        st.markdown("<div class='metric'><div class='metric-label'>02 · REVIEW</div><div class='metric-value'>Compare talent</div><p class='subtle'>See ranked matches, score components, strengths and qualification gaps.</p></div>", unsafe_allow_html=True)
    with third:
        st.markdown("<div class='metric'><div class='metric-label'>03 · REVISIT</div><div class='metric-value'>Explore history</div><p class='subtle'>Return to reports from earlier screening sessions.</p></div>", unsafe_allow_html=True)
    try:
        recent = get_history(limit=5).get("items", [])
        if recent:
            st.markdown("### Recent screenings")
            for item in recent:
                st.markdown(f"**{item.get('job_title') or 'Untitled role'}** · {item.get('candidate_count', 0)} candidates · {item.get('created_at', '')[:10]} · Top match {(item.get('top_score') or 0):.0f}%")
    except ApiError:
        st.caption("Connect the backend to see recent screenings.")

elif page == "Screen resumes":
    st.markdown('<div class="eyebrow">New assessment</div>', unsafe_allow_html=True)
    st.title("Screen resumes")
    st.write("Describe the role and add candidate documents. Screening is processed by your connected backend.")
    with st.form("screening_form"):
        left, right = st.columns(2)
        with left:
            title = st.text_input("Job title *", placeholder="e.g. Senior Data Analyst")
            company = st.text_input("Company", placeholder="Optional")
            required = st.text_input("Required skills", placeholder="Python, SQL, stakeholder communication", help="Separate skills with commas")
            preferred = st.text_input("Preferred skills", placeholder="Cloud platforms, experimentation", help="Separate skills with commas")
            years = st.number_input("Minimum years of experience", min_value=0.0, max_value=80.0, step=1.0, value=0.0)
        with right:
            description = st.text_area("Job description *", height=220, placeholder="Describe responsibilities, qualifications, and what success looks like in this role.")
        uploads = st.file_uploader("Candidate resumes *", type=["pdf", "docx"], accept_multiple_files=True, help="PDF and DOCX only. Upload size and batch limits are enforced by the backend.")
        submitted = st.form_submit_button("Run screening", type="primary", use_container_width=True)
    if uploads:
        st.caption(f"{len(uploads)} file(s) ready · PDF and DOCX · Maximum {os.getenv('MAX_FILE_SIZE_MB', '5')} MB each")
    if submitted:
        errors = upload_validation(uploads, max_files=int(os.getenv("MAX_UPLOAD_FILES", "20")), max_file_size_bytes=int(float(os.getenv("MAX_FILE_SIZE_MB", "5")) * 1024 * 1024))
        if not title.strip():
            errors.append("Add a job title before screening.")
        if not description.strip():
            errors.append("Add a job description before screening.")
        for error in errors:
            st.error(error)
        if not errors:
            if len({item.name for item in uploads}) != len(uploads):
                st.warning("Some uploaded files share a filename. The backend will process each file independently.")
            job = {"title": title.strip(), "company": company.strip() or None, "description": description.strip(), "required_skills": [skill.strip() for skill in required.split(",") if skill.strip()], "preferred_skills": [skill.strip() for skill in preferred.split(",") if skill.strip()]}
            if years > 0:
                job["minimum_years_experience"] = years
            mime = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
            file_data = [(item.name, item.getvalue(), mime[Path(item.name).suffix.lower().lstrip(".")]) for item in uploads]
            progress = st.progress(0, text="Preparing documents…")
            try:
                progress.progress(15, text=f"Sending {len(file_data)} resumes to the screening service…")
                with st.spinner("Screening candidates. This may take a few minutes…"):
                    payload = screen_resumes(job, file_data)
                progress.progress(100, text="Screening complete")
                st.session_state.current_report = payload.get("result", {})
                st.session_state.current_failures = payload.get("failures", [])
                st.session_state.pending_page = "Results"
                st.rerun()
            except ApiError as exc:
                progress.empty()
                st.error(str(exc))

elif page == "Results":
    if st.session_state.get("current_report"):
        _show_result({"result": st.session_state.current_report, "failures": st.session_state.get("current_failures", [])})
    else:
        st.title("Results")
        st.info("Run a new screening or open a previous report from Screening history.")
        st.button("Screen resumes", type="primary", on_click=_go_to_screening)

elif page == "Screening history":
    st.markdown('<div class="eyebrow">Your workspace</div>', unsafe_allow_html=True)
    st.title("Screening history")
    st.write("Review reports from previous screening sessions.")
    try:
        items = get_history(limit=100).get("items", [])
        if not items:
            st.info("No screening sessions yet. Your completed screenings will appear here.")
        else:
            st.markdown(f"**{len(items)} sessions**")
            for item in items:
                with st.container(border=True):
                    columns = st.columns([3, 1, 1, 1, 1.2])
                    columns[0].markdown(f"**{item.get('job_title') or 'Untitled role'}**\n\n{item.get('company') or 'Company not specified'} · {item.get('created_at', '')[:10]}")
                    columns[1].metric("Candidates", item.get("candidate_count", 0))
                    columns[2].metric("Average", f"{item['average_score']:.0f}%" if item.get("average_score") is not None else "—")
                    columns[3].metric("Top score", f"{item['top_score']:.0f}%" if item.get("top_score") is not None else "—")
                    if columns[4].button("Open report", key=f"open_{item['screening_id']}", use_container_width=True):
                        _load_history_report(item["screening_id"])
                        st.rerun()
    except ApiError as exc:
        st.error(str(exc))

