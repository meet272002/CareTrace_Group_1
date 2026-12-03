"""
CareTrace – Streamlit Frontend Application.

Pages:
  🔐 Login / Register
  🏠 Dashboard
  🎙️ Record Health  ← now has two tabs: Live Mic Recording + File Upload
  📋 Health History
  📊 Health Summary
  🩺 Appointment Prep
"""

import io
from datetime import date, timedelta

import streamlit as st
import frontend.app_client as api

# ---------------------------------------------------------------------------
# Page config (must be first Streamlit call)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="CareTrace",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS – glassmorphism, gradients, micro-animations
# ---------------------------------------------------------------------------
st.markdown("""
<style>
/* ---- Google Font ---- */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif !important;
}

/* ---- Dark gradient background ---- */
.stApp {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 50%, #0f172a 100%);
    min-height: 100vh;
}

/* ---- Glassmorphism card ---- */
.glass-card {
    background: rgba(255,255,255,0.05);
    border: 1px solid rgba(255,255,255,0.1);
    border-radius: 16px;
    padding: 24px;
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    margin-bottom: 16px;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.glass-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 32px rgba(99,102,241,0.2);
}

/* ---- Header gradient text ---- */
.gradient-text {
    background: linear-gradient(90deg, #6366f1, #8b5cf6, #a78bfa);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    font-weight: 700;
}

/* ---- Metric cards ---- */
.metric-card {
    background: linear-gradient(135deg, rgba(99,102,241,0.15), rgba(139,92,246,0.1));
    border: 1px solid rgba(99,102,241,0.3);
    border-radius: 12px;
    padding: 20px;
    text-align: center;
    transition: all 0.2s ease;
}
.metric-card:hover {
    border-color: rgba(99,102,241,0.6);
    background: linear-gradient(135deg, rgba(99,102,241,0.25), rgba(139,92,246,0.15));
}
.metric-number {
    font-size: 2.5em;
    font-weight: 700;
    color: #818cf8;
}
.metric-label {
    font-size: 0.85em;
    color: #94a3b8;
    margin-top: 4px;
}

/* ---- Timeline entry ---- */
.timeline-entry {
    border-left: 3px solid #6366f1;
    padding-left: 16px;
    margin-bottom: 20px;
    position: relative;
}
.timeline-entry::before {
    content: '';
    width: 12px;
    height: 12px;
    background: #6366f1;
    border-radius: 50%;
    position: absolute;
    left: -7.5px;
    top: 4px;
}
.timeline-date {
    font-size: 0.8em;
    color: #64748b;
    font-weight: 500;
}
.timeline-title {
    font-size: 1em;
    color: #e2e8f0;
    font-weight: 600;
    margin: 4px 0;
}
.timeline-body {
    font-size: 0.9em;
    color: #94a3b8;
}

/* ---- Tag / badge ---- */
.tag {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 20px;
    font-size: 0.75em;
    font-weight: 600;
    margin: 2px;
}
.tag-present  { background: rgba(16,185,129,0.15); color: #34d399; border: 1px solid rgba(16,185,129,0.3); }
.tag-absent   { background: rgba(239,68,68,0.15);  color: #f87171; border: 1px solid rgba(239,68,68,0.3); }
.tag-unclear  { background: rgba(245,158,11,0.15); color: #fbbf24; border: 1px solid rgba(245,158,11,0.3); }
.tag-med      { background: rgba(99,102,241,0.15); color: #818cf8; border: 1px solid rgba(99,102,241,0.3); }
.tag-cond     { background: rgba(236,72,153,0.15); color: #f472b6; border: 1px solid rgba(236,72,153,0.3); }

/* ---- Sidebar ---- */
[data-testid="stSidebar"] {
    background: rgba(15,23,42,0.95) !important;
    border-right: 1px solid rgba(255,255,255,0.08) !important;
}

/* ---- Buttons ---- */
.stButton > button {
    background: linear-gradient(135deg, #6366f1, #8b5cf6) !important;
    color: white !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 10px 24px !important;
    font-weight: 600 !important;
    transition: all 0.2s ease !important;
}
.stButton > button:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 20px rgba(99,102,241,0.4) !important;
}

/* ---- Input fields ---- */
.stTextInput input, .stPasswordInput input, .stSelectbox select,
.stTextArea textarea {
    background: rgba(255,255,255,0.05) !important;
    border: 1px solid rgba(255,255,255,0.15) !important;
    color: #e2e8f0 !important;
    border-radius: 8px !important;
}

/* ---- Disclaimer box ---- */
.disclaimer-box {
    background: rgba(245,158,11,0.08);
    border: 1px solid rgba(245,158,11,0.25);
    border-radius: 10px;
    padding: 12px 16px;
    color: #fbbf24;
    font-size: 0.82em;
    margin-top: 16px;
}

/* ---- Success / Error ---- */
.success-box {
    background: rgba(16,185,129,0.1);
    border: 1px solid rgba(16,185,129,0.25);
    border-radius: 10px;
    padding: 12px 16px;
    color: #34d399;
    margin: 8px 0;
}
.error-box {
    background: rgba(239,68,68,0.1);
    border: 1px solid rgba(239,68,68,0.25);
    border-radius: 10px;
    padding: 12px 16px;
    color: #f87171;
    margin: 8px 0;
}

/* ---- Processing step list ---- */
.step-list { list-style: none; padding: 0; }
.step-list li {
    padding: 6px 0;
    color: #94a3b8;
    font-size: 0.9em;
    display: flex;
    align-items: center;
    gap: 8px;
}
.step-list li.done   { color: #34d399; }
.step-list li.active { color: #818cf8; font-weight: 600; }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------

def _lang_name(code: str) -> str:
    return {"en": "English", "hi": "Hindi", "gu": "Gujarati"}.get(code, code.upper())


def _symptom_tag(status: str) -> str:
    css = {"present": "tag-present", "absent": "tag-absent"}.get(status, "tag-unclear")
    return f'<span class="tag {css}">{status}</span>'


def _success(msg: str):
    st.markdown(f'<div class="success-box">✅ {msg}</div>', unsafe_allow_html=True)


def _error(msg: str):
    st.markdown(f'<div class="error-box">❌ {msg}</div>', unsafe_allow_html=True)


def _disclaimer():
    st.markdown(
        '<div class="disclaimer-box">⚠️ <strong>Medical Disclaimer:</strong> '
        'CareTrace stores and summarises patient-reported information. '
        'It does <strong>not</strong> diagnose, prescribe, or replace professional medical advice. '
        'Always consult a qualified healthcare provider for medical decisions.</div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Auth pages
# ---------------------------------------------------------------------------

def page_login():
    st.markdown('<h1 class="gradient-text">🩺 CareTrace</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p style="color:#94a3b8;font-size:1.1em;">AI-powered Personal Healthcare Timeline &amp; '
        'Medical Appointment Preparation Assistant</p>',
        unsafe_allow_html=True,
    )
    st.markdown("---")

    tab_login, tab_register = st.tabs(["🔐 Sign In", "📝 Create Account"])

    with tab_login:
        st.markdown("### Welcome back")
        with st.form("login_form"):
            email = st.text_input("Email", placeholder="your@email.com", key="login_email")
            password = st.text_input("Password", type="password", key="login_pass")
            submitted = st.form_submit_button("Sign In", use_container_width=True)

        if submitted:
            if not email or not password:
                _error("Please enter your email and password.")
            else:
                with st.spinner("Signing in…"):
                    result = api.login(email, password)
                if result["success"]:
                    _success(f"Welcome back, {st.session_state.get('patient_name', '')}!")
                    st.rerun()
                else:
                    _error(result.get("error", "Login failed."))

    with tab_register:
        st.markdown("### Create your account")
        with st.form("register_form"):
            name = st.text_input("Full Name", placeholder="Your name", key="reg_name")
            email_r = st.text_input("Email", placeholder="your@email.com", key="reg_email")
            mobile = st.text_input("Mobile (optional)", placeholder="+91 9876543210", key="reg_mobile")
            password_r = st.text_input("Password (min 8 chars)", type="password", key="reg_pass")
            password_c = st.text_input("Confirm Password", type="password", key="reg_conf")
            submitted_r = st.form_submit_button("Create Account", use_container_width=True)

        if submitted_r:
            if not name or not email_r or not password_r:
                _error("Name, email, and password are required.")
            elif password_r != password_c:
                _error("Passwords do not match.")
            elif len(password_r) < 8:
                _error("Password must be at least 8 characters.")
            else:
                with st.spinner("Creating account…"):
                    result = api.register(name, email_r, password_r, mobile)
                if result["success"]:
                    _success("Account created! Please sign in.")
                else:
                    _error(result.get("error", "Registration failed."))

    _disclaimer()


# ---------------------------------------------------------------------------
# Sidebar navigation
# ---------------------------------------------------------------------------

PAGES = {
    "🏠 Dashboard": "dashboard",
    "🎙️ Record Health": "record",
    "📋 Health History": "history",
    "📊 Health Summary": "summary",
    "🩺 Appointment Prep": "appointment",
}


def _sidebar():
    with st.sidebar:
        st.markdown(
            '<h2 class="gradient-text" style="margin-bottom:4px;">🩺 CareTrace</h2>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<p style="color:#64748b;font-size:0.85em;">👤 {st.session_state.get("patient_name","")}</p>',
            unsafe_allow_html=True,
        )
        st.markdown("---")

        # Navigation
        for label in PAGES:
            if st.button(label, use_container_width=True, key=f"nav_{label}"):
                st.session_state["current_page"] = PAGES[label]
                st.rerun()

        st.markdown("---")

        # Backend status
        if api.health_check():
            st.markdown('🟢 <span style="color:#34d399;font-size:0.85em;">Backend connected</span>', unsafe_allow_html=True)
        else:
            st.markdown('🔴 <span style="color:#f87171;font-size:0.85em;">Backend offline</span>', unsafe_allow_html=True)

        st.markdown("---")
        if st.button("🚪 Sign Out", use_container_width=True):
            api.logout()
            st.rerun()


# ---------------------------------------------------------------------------
# Dashboard page
# ---------------------------------------------------------------------------

def page_dashboard():
    st.markdown('<h1 class="gradient-text">🏠 Dashboard</h1>', unsafe_allow_html=True)
    st.markdown(f'<p style="color:#94a3b8;">Good to see you, <strong>{st.session_state.get("patient_name", "")}</strong>!</p>', unsafe_allow_html=True)

    with st.spinner("Loading your health overview…"):
        records = api.get_records()
        issues_data = api.get_all_issues()
        timeline = api.get_timeline(limit=5)

    # Metrics row
    symptoms = issues_data.get("symptoms", [])
    meds = issues_data.get("medications", [])
    conds = issues_data.get("conditions", [])

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f'<div class="metric-card"><div class="metric-number">{len(records)}</div><div class="metric-label">📝 Health Records</div></div>', unsafe_allow_html=True)
    with col2:
        present = sum(1 for s in symptoms if s.get("status") == "present")
        st.markdown(f'<div class="metric-card"><div class="metric-number">{present}</div><div class="metric-label">🤒 Active Symptoms</div></div>', unsafe_allow_html=True)
    with col3:
        st.markdown(f'<div class="metric-card"><div class="metric-number">{len(meds)}</div><div class="metric-label">💊 Medications</div></div>', unsafe_allow_html=True)
    with col4:
        st.markdown(f'<div class="metric-card"><div class="metric-number">{len(conds)}</div><div class="metric-label">🏥 Conditions</div></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    col_left, col_right = st.columns([3, 2])

    with col_left:
        st.markdown("### 📅 Recent Health Records")
        recent_records = timeline.get("records", [])
        if recent_records:
            for rec in recent_records:
                date_str = rec.get("recording_date") or rec.get("created_at", "")[:10]
                lang = _lang_name(rec.get("detected_language", "en"))
                syms = [s["name"] for s in rec.get("symptoms", []) if s.get("status") == "present"]
                sym_txt = ", ".join(syms[:3]) + ("…" if len(syms) > 3 else "") if syms else "No symptoms extracted yet"
                st.markdown(
                    f'<div class="timeline-entry">'
                    f'<div class="timeline-date">📅 {date_str} · {lang}</div>'
                    f'<div class="timeline-title">Record #{rec["id"]}</div>'
                    f'<div class="timeline-body">{sym_txt}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.info("No records yet. Use '🎙️ Record Health' to add your first record.")

    with col_right:
        st.markdown("### 🤒 Active Symptoms")
        present_syms = [s for s in symptoms if s.get("status") == "present"]
        if present_syms:
            for s in present_syms[:8]:
                sev = s.get("severity") or ""
                dur = s.get("duration") or ""
                detail = " · ".join(filter(None, [sev, dur]))
                detail_html = f'<br><small style="color:#94a3b8;">{detail}</small>' if detail else ""
                st.markdown(
                    f'<div class="glass-card" style="padding:12px;">'
                    f'<strong style="color:#e2e8f0;">{s["name"]}</strong>'
                    f'{detail_html}'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.info("No active symptoms tracked yet.")

    _disclaimer()


# ---------------------------------------------------------------------------
# Record Health page  (Live Mic + File Upload tabs)
# ---------------------------------------------------------------------------

def _show_processing_result(result: dict):
    """Shared display for transcription API result (used by both tabs)."""
    if result.get("success"):
        _success("Recording processed and saved successfully!")

        r_col1, r_col2 = st.columns(2)
        with r_col1:
            lang_code = result.get("detected_language", "en")
            st.markdown(f"**📝 Original Transcript ({_lang_name(lang_code)}):**")
            st.text_area(
                "",
                value=result.get("original_transcript", ""),
                height=150,
                key="res_orig_tr",
                disabled=True,
            )
        with r_col2:
            st.markdown("**🌐 English Translation:**")
            st.text_area(
                "",
                value=result.get("english_transcript", ""),
                height=150,
                key="res_eng_tr",
                disabled=True,
            )

        extraction = result.get("extraction", {})
        if extraction.get("status") == "success":
            st.markdown("**🔬 Extracted Health Information:**")
            e_col1, e_col2, e_col3 = st.columns(3)
            with e_col1:
                st.metric("🤒 Symptoms", extraction.get("symptoms_count", 0))
            with e_col2:
                st.metric("💊 Medications", extraction.get("medications_count", 0))
            with e_col3:
                st.metric("🏥 Conditions", extraction.get("conditions_count", 0))
        elif extraction.get("status") == "failed":
            st.warning(
                f"⚠️ AI extraction failed ({extraction.get('error','')}). "
                "Transcript was saved. You can re-run extraction from Health History."
            )

        record = result.get("record", {})
        if record.get("id"):
            st.markdown("---")
            nav_col1, nav_col2, nav_col3 = st.columns(3)
            with nav_col1:
                if st.button("📋 View Timeline", key="nav_timeline_after_rec"):
                    st.session_state["current_page"] = "history"
                    st.rerun()
            with nav_col2:
                if st.button("📊 Health Summary", key="nav_summary_after_rec"):
                    st.session_state["current_page"] = "summary"
                    st.rerun()
            with nav_col3:
                if st.button("🏥 Appointment Prep", key="nav_apt_after_rec"):
                    st.session_state["current_page"] = "appointment"
                    st.rerun()
    else:
        _error(result.get("error", "Processing failed. Please try again."))


def _tab_live_recording():
    """Live browser microphone recording using Streamlit's built-in recorder."""

    st.markdown("""
    <div class="glass-card" style="margin-bottom:12px;">
        <strong style="color:#a5b4fc;">🎙️ Live Microphone Recording</strong><br>
        <small style="color:#64748b;">
            Record your health update directly using your browser microphone.
            Click the recording control to start and stop recording.
        </small>
    </div>
    """, unsafe_allow_html=True)

    # Language selection
    language = st.selectbox(
        "🌐 Recording Language",
        options=["en", "hi", "gu"],
        format_func=_lang_name,
        key="live_rec_language",
        help="Select the language you will speak in.",
    )

    st.markdown("""
    <small style="color:#64748b;">
        💡 <strong>Tips:</strong> Speak clearly and mention symptoms,
        duration, and severity.
    </small>
    """, unsafe_allow_html=True)

    # Built-in Streamlit microphone recorder
    recording = st.audio_input(
        "🎙️ Record your health update",
        sample_rate=16000,
        key="live_health_audio_input",
        help="Allow microphone permission when your browser asks.",
    )

    if recording is None:
        st.info("Start recording using the microphone control above.")
        return

    # Get recording details
    audio_bytes = recording.getvalue()
    filename = recording.name or "health_recording.wav"
    mime_type = recording.type or "audio/wav"
    size_bytes = len(audio_bytes)

    if not audio_bytes:
        st.warning("The recording is empty. Please record again.")
        return

    if size_bytes > 50 * 1024 * 1024:
        st.error("Recording exceeds the 50 MB limit. Please record a shorter update.")
        return

    st.audio(audio_bytes, format=mime_type)

    st.markdown(
        f'<small style="color:#64748b;">'
        f'File: {filename} · {size_bytes / 1024:.1f} KB · '
        f'Language: {_lang_name(language)}'
        f'</small>',
        unsafe_allow_html=True,
    )

    # Prevent processing the same recording multiple times
    import hashlib

    current_hash = hashlib.sha256(audio_bytes).hexdigest()
    last_hash = st.session_state.get("_last_recording_hash")

    if last_hash == current_hash:
        st.info("This recording has already been processed.")

        if "last_recording_result" in st.session_state:
            _show_processing_result(
                st.session_state["last_recording_result"]
            )

        return

    if st.button(
        "🚀 Process Recording",
        use_container_width=True,
        key="live_process_btn",
    ):

        progress_placeholder = st.empty()

        def set_progress(step: str):
            steps = [
                "Uploading audio",
                "Transcribing audio",
                "Translating transcript",
                "Extracting health information",
                "Saving health record",
            ]

            items = []
            found_active = False

            for current_step in steps:
                if current_step == step:
                    items.append(
                        f'<li class="active">⏳ {current_step}…</li>'
                    )
                    found_active = True
                elif not found_active:
                    items.append(
                        f'<li class="done">✅ {current_step}</li>'
                    )
                else:
                    items.append(
                        f'<li>🔲 {current_step}</li>'
                    )

            html = (
                '<ul class="step-list">'
                + "".join(items)
                + '</ul>'
            )

            progress_placeholder.markdown(
                html,
                unsafe_allow_html=True,
            )

        set_progress("Uploading audio")

        try:
            with st.spinner(
                "⏳ Processing recording... "
                "(transcription and AI extraction may take 1–3 minutes)"
            ):
                result = api.transcribe_audio(
                    audio_bytes=audio_bytes,
                    filename=filename,
                    language=language,
                    mime_type=mime_type,
                )

            progress_placeholder.empty()

            if result.get("success"):
                st.session_state["_last_recording_hash"] = current_hash
                st.session_state["last_recording_result"] = result

            st.markdown("---")
            _show_processing_result(result)

        except Exception as exc:
            progress_placeholder.empty()
            st.error(f"Recording processing failed: {exc}")


def _tab_file_upload():
    """📂 File upload tab (original functionality, preserved exactly)."""
    with st.container():
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)

        lang_col, info_col = st.columns([1, 2])
        with lang_col:
            language = st.selectbox(
                "Recording Language",
                options=["hi", "gu", "en"],
                format_func=_lang_name,
                key="rec_language",
            )
        with info_col:
            st.markdown("""
            **Supported formats:** WAV, MP3, M4A, OGG, WebM, FLAC  
            **Max size:** 50 MB  
            **Tips:** Speak clearly, mention symptom names, duration, and severity.
            """)

        audio_file = st.file_uploader(
            "Upload Audio Recording",
            type=["wav", "mp3", "m4a", "ogg", "webm", "flac"],
            key="audio_upload",
        )

        if audio_file:
            st.audio(audio_file)
            file_size_mb = len(audio_file.getvalue()) / (1024 * 1024)
            st.markdown(
                f'<small style="color:#64748b;">File: {audio_file.name} · {file_size_mb:.1f} MB · Language: {_lang_name(language)}</small>',
                unsafe_allow_html=True,
            )

            if st.button("🚀 Process Recording", use_container_width=True, key="process_btn"):
                with st.spinner("⏳ Processing… (this may take 1-3 minutes for transcription and AI extraction)"):
                    result = api.transcribe_audio(
                        audio_bytes=audio_file.getvalue(),
                        filename=audio_file.name,
                        language=language,
                    )

                st.markdown("---")
                _show_processing_result(result)

        st.markdown("</div>", unsafe_allow_html=True)


def page_record():
    st.markdown('<h1 class="gradient-text">🎙️ Record Health</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p style="color:#94a3b8;">Record a health update by speaking into your microphone '
        'or by uploading a pre-recorded audio file.</p>',
        unsafe_allow_html=True,
    )

    tab_live, tab_upload = st.tabs(["🎙️ Live Recording", "📂 Upload File"])

    with tab_live:
        _tab_live_recording()

    with tab_upload:
        _tab_file_upload()

    _disclaimer()


# ---------------------------------------------------------------------------
# Health History page
# ---------------------------------------------------------------------------

def page_history():
    st.markdown('<h1 class="gradient-text">📋 Health History</h1>', unsafe_allow_html=True)

    # Filters
    with st.expander("🔍 Filter Records", expanded=False):
        f_col1, f_col2, f_col3 = st.columns(3)
        with f_col1:
            start_d = st.date_input("From Date", value=None, key="hist_start")
        with f_col2:
            end_d = st.date_input("To Date", value=None, key="hist_end")
        with f_col3:
            keyword = st.text_input("Search keyword", placeholder="headache, fever…", key="hist_kw")

    start_str = str(start_d) if start_d else None
    end_str = str(end_d) if end_d else None
    kw = keyword.strip() if keyword else None

    with st.spinner("Loading records…"):
        timeline = api.get_timeline(start_date=start_str, end_date=end_str, keyword=kw, limit=50)

    records = timeline.get("records", [])
    total = timeline.get("total", 0)

    st.markdown(f'<p style="color:#64748b;">{total} record(s) found.</p>', unsafe_allow_html=True)

    if not records:
        st.info("No health records found. Try adjusting your filters or add a new record.")
        return

    for rec in records:
        rec_id = rec["id"]
        date_str = rec.get("recording_date") or rec.get("created_at", "")[:10]
        lang = _lang_name(rec.get("detected_language", "en"))
        symptoms = rec.get("symptoms", [])
        meds = rec.get("medications", [])
        conds = rec.get("conditions", [])
        ex_status = rec.get("extraction_status", "not_extracted")

        with st.expander(f"📅 {date_str} · Record #{rec_id} · {lang}", expanded=False):
            tab_trans, tab_issues, tab_summary = st.tabs(["📝 Transcript", "🔬 Issues", "📄 Summary"])

            with tab_trans:
                t_col1, t_col2 = st.columns(2)
                with t_col1:
                    st.markdown("**Original:**")
                    st.text_area("Original Transcript",value=rec.get("original_transcript", ""),height=120,key=f"orig_{rec_id}",disabled=True,label_visibility="collapsed")
                with t_col2:
                    st.markdown("**English:**")
                    st.text_area("English Transcript",value=rec.get("english_transcript", ""),height=120,key=f"eng_{rec_id}",disabled=True,label_visibility="collapsed")

            with tab_issues:
                if ex_status != "success" or not symptoms:
                    if st.button(f"🔬 Run AI Extraction", key=f"extract_{rec_id}"):
                        with st.spinner("Running extraction…"):
                            result = api.trigger_extraction(rec_id)
                        if result.get("status") == "success":
                            _success("Extraction complete! Reload to see results.")
                            st.rerun()
                        else:
                            _error(result.get("error", "Extraction failed."))
                    if ex_status == "error":
                        st.warning("Previous extraction failed. Click above to retry.")
                else:
                    if symptoms:
                        st.markdown("**🤒 Symptoms:**")
                        for s in symptoms:
                            tag = _symptom_tag(s.get("status", "unclear"))
                            detail_parts = [f"Duration: {s['duration']}" if s.get("duration") else "",
                                            f"Severity: {s['severity']}" if s.get("severity") else ""]
                            detail = " · ".join(filter(None, detail_parts))
                            detail_html = f'<br><small style="color:#64748b;">{detail}</small>' if detail else ""
                            st.markdown(
                                f'<div class="glass-card" style="padding:10px 14px;">'
                                f'<strong style="color:#e2e8f0;">{s["name"]}</strong> {tag}'
                                f'{detail_html}'
                                f'</div>',
                                unsafe_allow_html=True,
                            )
                    if meds:
                        st.markdown("**💊 Medications:**")
                        for m in meds:
                            st.markdown(
                                f'<span class="tag tag-med">💊 {m["medication_name"]}</span>',
                                unsafe_allow_html=True,
                            )
                    if conds:
                        st.markdown("**🏥 Conditions:**")
                        for c in conds:
                            st.markdown(
                                f'<span class="tag tag-cond">🏥 {c["condition_name"]} ({c["status"]})</span>',
                                unsafe_allow_html=True,
                            )

            with tab_summary:
                sum_lang = st.selectbox(
                    "Summary language",
                    ["en", "hi", "gu"],
                    format_func=_lang_name,
                    key=f"slang_{rec_id}",
                )
                s_col1, s_col2 = st.columns(2)
                with s_col1:
                    if st.button("📄 Generate Summary", key=f"gen_sum_{rec_id}", use_container_width=True):
                        with st.spinner("Generating summary…"):
                            summary = api.generate_record_summary(rec_id, sum_lang)
                        if summary:
                            st.session_state[f"summary_{rec_id}"] = summary
                        else:
                            _error("Summary generation failed. Check AI service.")
                with s_col2:
                    if st.button("⬇️ Download PDF", key=f"dl_sum_{rec_id}", use_container_width=True):
                        with st.spinner("Generating PDF…"):
                            pdf = api.download_record_summary_pdf(rec_id, sum_lang)
                        if pdf:
                            st.download_button(
                                "📥 Save PDF",
                                data=pdf,
                                file_name=f"record_{rec_id}_summary.pdf",
                                mime="application/pdf",
                                key=f"save_pdf_{rec_id}",
                            )
                        else:
                            _error("PDF generation failed.")

                if f"summary_{rec_id}" in st.session_state:
                    st.markdown(st.session_state[f"summary_{rec_id}"])


# ---------------------------------------------------------------------------
# Health Summary page
# ---------------------------------------------------------------------------

def page_summary():
    st.markdown('<h1 class="gradient-text">📊 Health Summary</h1>', unsafe_allow_html=True)
    st.markdown('<p style="color:#94a3b8;">Generate an overall health summary across all your records.</p>', unsafe_allow_html=True)

    with st.container():
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)

        col1, col2, col3 = st.columns(3)
        with col1:
            start_date = st.date_input("From Date (optional)", value=None, key="sum_start")
        with col2:
            end_date = st.date_input("To Date (optional)", value=None, key="sum_end")
        with col3:
            language = st.selectbox("Summary Language", ["en", "hi", "gu"], format_func=_lang_name, key="sum_lang")

        start_str = str(start_date) if start_date else None
        end_str = str(end_date) if end_date else None

        btn_col1, btn_col2 = st.columns(2)
        with btn_col1:
            gen_btn = st.button("🧠 Generate Summary", use_container_width=True, key="gen_pat_sum")
        with btn_col2:
            pdf_btn = st.button("⬇️ Download as PDF", use_container_width=True, key="dl_pat_sum")

        st.markdown("</div>", unsafe_allow_html=True)

    if gen_btn:
        with st.spinner("🤖 Generating comprehensive health summary… (may take 1-2 minutes)"):
            summary = api.generate_patient_summary(start_str, end_str, language)
        if summary:
            st.session_state["patient_summary"] = summary
        else:
            _error("Summary generation failed. Check if AI service is running.")

    if pdf_btn:
        with st.spinner("📄 Generating PDF…"):
            pdf = api.download_patient_summary_pdf(start_str, end_str, language)
        if pdf:
            st.download_button(
                "📥 Save Summary PDF",
                data=pdf,
                file_name="health_summary.pdf",
                mime="application/pdf",
            )
        else:
            _error("PDF generation failed.")

    if "patient_summary" in st.session_state:
        st.markdown("---")
        st.markdown("### 📊 Your Health Summary")
        st.markdown(
            f'<div class="glass-card">{st.session_state["patient_summary"]}</div>',
            unsafe_allow_html=True,
        )

    _disclaimer()


# ---------------------------------------------------------------------------
# Appointment Prep page
# ---------------------------------------------------------------------------

def page_appointment():
    st.markdown('<h1 class="gradient-text">🩺 Appointment Preparation</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p style="color:#94a3b8;">Generate a structured health report to bring to your doctor\'s appointment.</p>',
        unsafe_allow_html=True,
    )

    with st.container():
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)

        st.markdown("**Select the period to include in your appointment report:**")
        col1, col2, col3 = st.columns(3)
        with col1:
            start_date = st.date_input(
                "From Date (optional)",
                value=date.today() - timedelta(days=90),
                key="apt_start",
            )
        with col2:
            end_date = st.date_input("To Date (optional)", value=date.today(), key="apt_end")
        with col3:
            language = st.selectbox("Report Language", ["en", "hi", "gu"], format_func=_lang_name, key="apt_lang")

        start_str = str(start_date) if start_date else None
        end_str = str(end_date) if end_date else None

        btn_col1, btn_col2 = st.columns(2)
        with btn_col1:
            gen_btn = st.button("🏥 Generate Appointment Report", use_container_width=True, key="gen_apt")
        with btn_col2:
            pdf_btn = st.button("⬇️ Download as PDF", use_container_width=True, key="dl_apt")

        st.markdown("</div>", unsafe_allow_html=True)

    if gen_btn:
        with st.spinner("🤖 Generating appointment report… (this may take 1-2 minutes)"):
            report = api.generate_appointment_report(start_str, end_str, language)
        if report:
            st.session_state["appointment_report"] = report
        else:
            _error("Report generation failed. Check if AI service is running.")

    if pdf_btn:
        with st.spinner("📄 Generating PDF…"):
            pdf = api.download_appointment_pdf(start_str, end_str, language)
        if pdf:
            st.download_button(
                "📥 Save Appointment Report PDF",
                data=pdf,
                file_name="appointment_report.pdf",
                mime="application/pdf",
            )
        else:
            _error("PDF generation failed.")

    if "appointment_report" in st.session_state:
        st.markdown("---")
        st.markdown("### 🏥 Your Appointment Report")
        st.markdown(
            f'<div class="glass-card">{st.session_state["appointment_report"]}</div>',
            unsafe_allow_html=True,
        )

    _disclaimer()


# ---------------------------------------------------------------------------
# Main router
# ---------------------------------------------------------------------------

def main():
    # Initialize session state defaults
    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "dashboard"

    # Auth gate
    if not api.is_authenticated():
        page_login()
        return

    # Sidebar + page routing
    _sidebar()

    page = st.session_state.get("current_page", "dashboard")
    page_map = {
        "dashboard":   page_dashboard,
        "record":      page_record,
        "history":     page_history,
        "summary":     page_summary,
        "appointment": page_appointment,
    }
    page_fn = page_map.get(page, page_dashboard)
    page_fn()


if __name__ == "__main__":
    main()
else:
    main()
