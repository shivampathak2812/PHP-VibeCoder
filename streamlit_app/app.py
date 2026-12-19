import os
import re
import sys
import time
import shutil
import io
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

import streamlit as st


# ============================================================
# PROJECT PATH
# ============================================================

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


from agents.vibe_coder import PHPVibeCoder
from agents.code_understanding_agent import PHPCodeUnderstandingAgent
from agents.refactor_agent import PHPRefactorAgent
from agents.php_tester import PHPTester
from agents.project_editor import wants_change
from agents.explain_agent import PHPExplainAgent
from agents.intent_router import classify_intent, rule_based_intent, EXPLAIN, BUILD
from agents.gemini_model_manager import GeminiModelManager, _get_gemini_api_key
from agents.faq import answer_faq
from streamlit_app.theme import DARK_MODE_CSS, render_theme_toggle
from streamlit_app import jobs
from streamlit_app.rate_limiter import (
    GenerationLimiter,
    GENERATIONS_PER_WINDOW,
    WINDOW_SECONDS,
    GLOBAL_GENERATIONS_PER_HOUR,
    user_id_from_context,
)
from streamlit_app.history_store import (
    append_message,
    load_history,
    create_history,
    get_or_create_history,
    list_projects_with_history,
    save_explanation,
    load_explanation,
    list_explanations,
    append_explanation_message,
)


# ============================================================
# CONFIG
# ============================================================

GENERATED_PROJECTS_DIR = os.path.join(
    PROJECT_ROOT,
    "generated_projects"
)

UPLOADED_FILES_DIR = os.path.join(
    PROJECT_ROOT,
    "uploaded_files"
)

os.makedirs(UPLOADED_FILES_DIR, exist_ok=True)

# Generation limits are kept on the server (see rate_limiter.py), so
# refreshing the page or opening a new tab does not reset them.


st.set_page_config(
    page_title="PHP Vibe Coder",
    page_icon="🐘",
    layout="wide"
)


# ============================================================
# SESSION STATE
# ============================================================

defaults = {
    "current_project": None,
    "generation_response": None,
    "understanding_answer": None,
    "last_test_result": None,
    "selected_file": None,
    "uploaded_file_info": None,
    "upload_message": None,
    "active_chat": None,
    "active_explanation": None,
    "active_job": None,
}

for key, value in defaults.items():

    if key not in st.session_state:
        st.session_state[key] = value


# ============================================================
# HELPERS
# ============================================================

def get_project_directories():

    if not os.path.exists(GENERATED_PROJECTS_DIR):
        return []

    return sorted(
        [
            item
            for item in os.listdir(GENERATED_PROJECTS_DIR)
            if os.path.isdir(
                os.path.join(
                    GENERATED_PROJECTS_DIR,
                    item
                )
            )
        ]
    )


def get_project_files(project_name):

    if not project_name:
        return []

    project_path = os.path.join(
        GENERATED_PROJECTS_DIR,
        project_name
    )

    if not os.path.exists(project_path):
        return []

    files = []

    for root, _, filenames in os.walk(project_path):

        for filename in filenames:

            full_path = os.path.join(
                root,
                filename
            )

            relative_path = os.path.relpath(
                full_path,
                project_path
            )

            files.append(relative_path)

    return sorted(files)


def read_project_file(
    project_name,
    relative_file
):

    file_path = os.path.join(
        GENERATED_PROJECTS_DIR,
        project_name,
        relative_file
    )

    try:

        with open(
            file_path,
            "r",
            encoding="utf-8",
            errors="replace"
        ) as f:

            return f.read()

    except Exception as e:

        return f"Unable to read file:\n{e}"


@st.cache_resource
def get_generation_limiter():
    """One limiter shared by every session of this app process."""
    return GenerationLimiter()


def current_user_id():
    return user_id_from_context(st.context)


def generations_left():
    return get_generation_limiter().left(current_user_id())


def format_wait(seconds):
    minutes = max(1, round(seconds / 60))
    return f"{minutes} minute(s)"


def open_chat(project):
    st.session_state.active_chat = project
    st.session_state.active_explanation = None
    st.session_state.active_job = None
    st.session_state.current_project = project


def open_explanation(explanation_id):
    st.session_state.active_explanation = explanation_id
    st.session_state.active_chat = None
    st.session_state.active_job = None


def open_job(job_id):
    st.session_state.active_job = job_id
    st.session_state.active_chat = None
    st.session_state.active_explanation = None


def start_new_project():
    st.session_state.active_chat = None
    st.session_state.active_explanation = None
    st.session_state.active_job = None
    st.session_state.mode = "Generate Project"


def on_mode_change():
    st.session_state.active_chat = None
    st.session_state.active_explanation = None
    st.session_state.active_job = None


def build_generation_summary(result, files):

    lines = []

    if result.get("success"):
        lines.append(
            f"### Project ready ✓\n"
            f"Generated **{result.get('project')}** "
            f"with {len(files)} file(s)."
        )
    else:
        lines.append(
            f"Generated project **{result.get('project')}**, "
            "but PHP validation did not fully pass."
        )

    if result.get("validated") is False:
        lines.append(
            "PHP is not installed here, so syntax validation was skipped."
        )
    elif result.get("success"):
        lines.append(
            f"All PHP files passed syntax validation "
            f"(attempt {result.get('attempts', 1)})."
        )

    if result.get("error"):
        lines.append(f"Problem: `{result.get('error')}`")

    # No model line when no AI was used (exact cache or reused project).
    if result.get("model") and result.get("source") not in ("cache", "reuse"):
        lines.append(
            f"Model: `{result.get('model')}`"
            + (
                f" · thinking: `{result['thinking']}`"
                if result.get("thinking") else ""
            )
        )

    if files:
        lines.append(
            " ".join(f"`✓ {f}`" for f in files)
        )

    lines.append(
        "Ask me anything about this project in the box below: "
        "how a file works, where to change something, how to run it..."
    )

    return "\n\n".join(lines)


def show_error(message, error):
    """
    Show a friendly message when Gemini is overloaded or rate limited,
    otherwise show the full error with traceback.
    """

    error_text = str(error)

    if any(
        code in error_text
        for code in ["503", "UNAVAILABLE", "high demand"]
    ):

        st.warning(
            "Gemini is busy right now (high demand on Google's side). "
            "Please wait a minute and try again."
        )

        return

    if any(
        code in error_text
        for code in ["429", "RESOURCE_EXHAUSTED"]
    ):

        st.warning(
            "All AI models are busy or out of quota right now. "
            "Please wait a bit and try again."
        )

        return

    if "GEMINI_API_KEY not found" in error_text:

        st.warning(
            "No Gemini API key configured on the server. "
            "Add GEMINI_API_KEY to .env or Streamlit secrets."
        )

        return

    st.error(message)

    st.exception(error)



# How often the live preview is redrawn while a project streams in.
LIVE_PREVIEW_INTERVAL_SECONDS = 0.5

# Only the end of the answer is shown, so redrawing stays fast.
LIVE_PREVIEW_TAIL_CHARS = 2500



FILE_BLOCK_PATTERN = re.compile(
    r"^FILE:\s*(\S+)\s*\n(?:```[\w+-]*\n)?(.*?)(?=^FILE:|\Z)",
    re.MULTILINE | re.DOTALL
)



# ------------------------------------------------------------
# "Thinking" status: rotating words + running timer, like Claude.
# Pure CSS animation, so it keeps moving even while Python is busy
# (generation, tests) and no reruns are needed.
# ------------------------------------------------------------

BUILD_WORDS = [
    "Vibing", "Brewing PHP", "Sketching the structure", "Wiring routes",
    "Preparing statements", "Taming arrays", "Polishing pixels",
    "Sprinkling semicolons", "Herding elephants", "Escaping strings",
    "Seeding the database", "Testing every page", "Fixing the edges",
    "Almost there",
]
EXPLAIN_WORDS = [
    "Thinking", "Reading the PHP docs", "Connecting the dots",
    "Brewing an answer", "Writing examples", "Double-checking",
]


def thinking_html(words, note="", elapsed=0):
    """
    Animated status line: (spinner) <rotating word>… · 1m 05s
    elapsed: seconds already passed, so the timer continues correctly
    when the page is opened again while a job is running.
    """

    step = 2.6
    count = len(words)
    name = "vcw" + format(abs(hash(tuple(words))) % 10**8, "x")
    frames = " ".join(
        f'{i * 100 / count:.3f}% {{content:"{w}…";}}' for i, w in enumerate(words)
    )
    note_html = f'<span class="vc-think-note">{note}</span>' if note else ""

    return (
        f"<style>@keyframes {name} {{{frames} 100% {{content:\"{words[0]}…\";}}}}"
        f" .vc-word.{name}::after {{content:\"{words[0]}…\";"
        f" animation:{name} {count * step}s step-end infinite, vc-shimmer 2s linear infinite;"
        f" animation-delay:var(--vc-d, 0s), 0s;}}</style>"
        f'<div class="vc-think" style="--vc-d:-{int(elapsed)}s"><span class="vc-spark"></span>'
        f'<span class="vc-word {name}"></span>'
        '<span class="vc-sep">·</span><span class="vc-timer"></span>'
        f"{note_html}</div>"
    )


def show_thinking(placeholder, words, note=""):
    placeholder.markdown(thinking_html(words, note), unsafe_allow_html=True)


def stream_with_thinking(chunks, placeholder):
    """Clears the thinking line when the first words arrive."""

    first = True

    for chunk in chunks:
        if first:
            placeholder.empty()
            first = False
        yield chunk

    if first:
        placeholder.empty()


def detect_request_type(text, choice):
    """
    choice: "Auto", "Explain only" or "Build project" from the UI.
    Returns EXPLAIN or BUILD.
    """

    if choice == "Explain only":
        return EXPLAIN

    if choice == "Build project":
        return BUILD

    # Auto: free rules first, Gemini only if the rules are unsure.
    intent = rule_based_intent(text)

    if intent:
        return intent

    return classify_intent(
        text,
        model_manager=GeminiModelManager()
    )


def show_explanation(question):

    agent = PHPExplainAgent()

    # Looking up PHP docs happens before the first word appears.
    thinking = st.empty()
    show_thinking(thinking, EXPLAIN_WORDS)

    try:

        prompt = agent.build_prompt(question)

    except Exception as e:

        thinking.empty()
        show_error("Error while explaining.", e)

        return

    # The answer appears word by word.
    try:

        answer = st.write_stream(
            stream_with_thinking(agent.explain_stream(prompt), thinking)
        )

    except Exception as e:

        show_error("Error while explaining.", e)

        return

    model = agent.model_manager.last_model

    if model:
        st.caption(f"Model: {model}")

    # Saved to the sidebar so it can be reopened (and continued) later.
    try:
        return save_explanation(
            question,
            answer,
            model
        )
    except Exception as e:
        st.caption(f"Could not save this explanation: {e}")

    return None





NAME_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with",
    "using", "use", "me", "my", "i", "want", "need", "please", "that",
    "which", "is", "it", "can", "should", "will", "be", "by", "from",
    "create", "build", "make", "generate", "develop", "write", "give",
    "php", "project", "app", "application", "complete", "full", "simple",
    "banao", "bana", "do", "de", "ek", "mujhe", "chahiye", "aur", "ka",
    "ki", "ke", "mein", "me",
}


def make_project_name(requirement):
    """
    Builds a folder name from the requirement, e.g.
    "create a login system with mysql" -> "login-system-mysql".
    Adds -2, -3 ... if that folder already exists.
    """

    words = re.findall(
        r"[a-z0-9]+",
        requirement.lower()
    )

    keep = [
        w for w in words
        if w not in NAME_STOPWORDS
    ][:3]

    base = "-".join(keep) or "php-project"

    name = base
    number = 2

    existing = set(get_project_directories())

    while name in existing:
        name = f"{base}-{number}"
        number += 1

    return name


def get_language(filename):

    ext = os.path.splitext(
        filename
    )[1].lower()

    languages = {
        ".php": "php",
        ".js": "javascript",
        ".css": "css",
        ".json": "json",
        ".sql": "sql",
        ".ini": "ini",
        ".md": "markdown",
        ".html": "html",
        ".xml": "xml",
        ".yaml": "yaml",
        ".yml": "yaml",
    }

    return languages.get(
        ext,
        "text"
    )


def sanitize_filename(filename):

    filename = os.path.basename(
        filename
    )

    return filename.replace(
        "..",
        "_"
    )


def format_file_size(size_bytes):

    if size_bytes < 1024:
        return f"{size_bytes} B"

    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.2f} KB"

    if size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"

    return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def save_uploaded_file(uploaded_file):

    if uploaded_file is None:
        return None

    filename = sanitize_filename(
        uploaded_file.name
    )

    destination = os.path.join(
        UPLOADED_FILES_DIR,
        filename
    )

    with open(
        destination,
        "wb"
    ) as output_file:

        output_file.write(
            uploaded_file.getbuffer()
        )

    return destination


def update_project_file(
    project_name,
    relative_file,
    uploaded_file
):

    if not project_name:
        raise ValueError(
            "Please select a project."
        )

    if not relative_file:
        raise ValueError(
            "Please select a project file."
        )

    project_dir = os.path.abspath(
        os.path.join(
            GENERATED_PROJECTS_DIR,
            project_name
        )
    )

    target_path = os.path.abspath(
        os.path.join(
            project_dir,
            relative_file
        )
    )

    if not target_path.startswith(
        project_dir + os.sep
    ):
        raise ValueError(
            "Invalid file path."
        )

    if not os.path.isfile(target_path):
        raise FileNotFoundError(
            f"Project file does not exist: {relative_file}"
        )

    data = uploaded_file.getbuffer()

    with open(
        target_path,
        "wb"
    ) as output_file:

        output_file.write(data)

    return target_path


def select_project(label="Select Project"):

    projects = get_project_directories()

    if not projects:

        st.warning(
            "No generated projects found."
        )

        return None

    current = st.session_state.current_project

    if current in projects:

        default_index = projects.index(
            current
        )

    else:

        default_index = 0

    project = st.selectbox(
        label,
        projects,
        index=default_index
    )

    return project


def display_file_tree(files):

    st.subheader(
        "Project Structure"
    )

    for file in files:

        normalized = file.replace(
            "\\",
            "/"
        )

        parts = normalized.split("/")

        indent = ""

        for index, part in enumerate(parts):

            if index == len(parts) - 1:

                st.write(
                    f"{indent}📄 `{part}`"
                )

            else:

                st.write(
                    f"{indent}📁 `{part}`"
                )

            indent += "　"


def display_test_result(result):

    if not result:
        return

    total = result.get(
        "total_files",
        0
    )

    passed = result.get(
        "passed",
        0
    )

    failed = result.get(
        "failed",
        0
    )

    st.subheader(
        "Test Results"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "PHP Files",
        total
    )

    col2.metric(
        "Passed",
        passed
    )

    col3.metric(
        "Failed",
        failed
    )

    if failed == 0:

        st.success(
            f"All {passed}/{total} PHP files passed syntax validation."
        )

    else:

        st.error(
            f"{failed} PHP file(s) failed validation."
        )

        failures = result.get(
            "failures",
            []
        )

        for failure in failures:

            filename = failure.get(
                "file",
                "Unknown file"
            )

            error = failure.get(
                "error",
                "Unknown error"
            )

            with st.expander(
                filename
            ):

                st.code(
                    error
                )


# ============================================================
# LOOK & FEEL (colours come from .streamlit/config.toml)
# ============================================================

ACCENT = "#777BB4"

AVATARS = {"user": "🧑‍💻", "assistant": "🐘"}


def chat_bubble(role):
    """st.chat_message with the app's own avatars."""
    return st.chat_message(role, avatar=AVATARS.get(role))

st.markdown(
    """
    <style>
    :root {--vc-brand:#4f46e5; --vc-brand-2:#7c3aed; --vc-ink:#0f172a;
           --vc-muted:#64748b; --vc-line:#e3e6ee; --vc-soft:#eef0fd;
           --vc-surface:#ffffff; --vc-page:#ffffff;}

    /* Page: soft glow behind the content */
    [data-testid="stAppViewContainer"] > .main, .stMain {
        background:
          radial-gradient(900px 420px at 50% -120px, rgba(99,102,241,.13), transparent 70%),
          radial-gradient(600px 300px at 100% 0, rgba(168,85,247,.08), transparent 70%),
          var(--vc-page);}
    [data-testid="stHeader"] {background:rgba(255,255,255,.78);
               backdrop-filter:saturate(180%) blur(10px);}

    /* Readable column, like a chat app. */
    .block-container {max-width: 940px; padding-top: 2.2rem;
                      padding-bottom: 7rem;}

    /* Headings inside answers stay modest. */
    [data-testid="stChatMessage"] h1 {font-size: 1.35rem;}
    [data-testid="stChatMessage"] h2 {font-size: 1.2rem;}
    [data-testid="stChatMessage"] h3 {font-size: 1.05rem;}
    [data-testid="stChatMessage"] h4 {font-size: 1rem;}

    /* Sidebar */
    [data-testid="stSidebar"] {border-right:1px solid var(--vc-line);}
    .vc-brand {display:flex; align-items:center; gap:10px;
               font-weight:800; font-size:1.12rem; margin:0 0 .6rem;
               color:var(--vc-ink); letter-spacing:-.01em;}
    .vc-brand small {display:block; font-size:.7rem; font-weight:600;
               color:var(--vc-muted); letter-spacing:0;}
    .vc-logo {width:34px; height:34px; border-radius:10px;
              background:linear-gradient(135deg,var(--vc-brand),var(--vc-brand-2));
              color:#fff; display:grid; place-items:center;
              font-size:.7rem; font-weight:800; letter-spacing:.3px;
              box-shadow:0 8px 18px -8px rgba(79,70,229,.7);}
    .vc-group {font-size:.68rem; font-weight:700; text-transform:uppercase;
               letter-spacing:.09em; color:#94a3b8; margin:.9rem 0 .15rem .4rem;}
    .vc-badge {display:inline-flex; align-items:center; gap:6px;
               border:1px solid var(--vc-line); background:var(--vc-surface);
               border-radius:999px; padding:.25rem .7rem; font-size:.76rem;
               font-weight:600; color:#334155;
               box-shadow:0 1px 2px rgba(15,23,42,.05);}
    .vc-badge b {color:#16a34a;}
    .st-key-new_project_button button {
        background:linear-gradient(135deg,var(--vc-brand),var(--vc-brand-2));
        border:0; font-weight:600; box-shadow:0 10px 22px -12px rgba(79,70,229,.8);}
    .st-key-new_project_button button:hover {filter:brightness(1.07);}


    /* History list: compact, left aligned rows. */
    :is(.st-key-history_list, .st-key-running_jobs) button {justify-content:flex-start;
               padding:.32rem .6rem; min-height:2.05rem; width:100%;
               border:1px solid transparent; background:transparent;
               color:#334155; transition:background .15s, border-color .15s;}
    :is(.st-key-history_list, .st-key-running_jobs) button:hover {background:var(--vc-surface);
               border-color:var(--vc-line); color:var(--vc-ink);
               box-shadow:0 1px 2px rgba(15,23,42,.05);}
    :is(.st-key-history_list, .st-key-running_jobs) button[kind="primary"],
    :is(.st-key-history_list, .st-key-running_jobs) button[data-testid="stBaseButton-primary"] {
               background:var(--vc-soft); color:var(--vc-brand);
               border-color:#dcdffb; box-shadow:none;}
    :is(.st-key-history_list, .st-key-running_jobs) button > div,
    :is(.st-key-history_list, .st-key-running_jobs) button > div > span {width:100%;
               justify-content:flex-start;}
    :is(.st-key-history_list, .st-key-running_jobs) button p {text-align:left; white-space:nowrap;
               overflow:hidden; text-overflow:ellipsis; font-size:.87rem;}
    .st-key-history_list [data-testid="stVerticalBlock"] {gap:.12rem;}

    /* Home */
    .block-container:has(.vc-hero) {padding-top:3.4rem; padding-bottom:1rem;}
    .vc-hero {text-align:center; margin:clamp(.5rem, 3vh, 2.2rem) 0 1.4rem;}
    .vc-hero .vc-logo {width:46px; height:46px; border-radius:14px;
               font-size:.85rem; margin:0 auto .8rem;
               box-shadow:0 18px 40px -16px rgba(79,70,229,.75);}
    .vc-pill {display:inline-flex; align-items:center; gap:8px;
               padding:.3rem .8rem .3rem .45rem; border-radius:999px;
               background:var(--vc-surface); border:1px solid var(--vc-line);
               font-size:.8rem; font-weight:600; color:#475569;
               box-shadow:0 1px 2px rgba(15,23,42,.05); margin-bottom:.7rem;}
    .vc-pill span {background:var(--vc-soft); color:var(--vc-brand);
               border-radius:999px; padding:.08rem .5rem; font-size:.72rem;}
    .vc-hero h1 {font-size:clamp(1.8rem, 3.2vw, 2.4rem); font-weight:800; margin:0; padding:0;
               letter-spacing:-.035em; color:var(--vc-ink); line-height:1.1;}
    .vc-hero h1 em {font-style:normal;
               background:linear-gradient(100deg,var(--vc-brand),var(--vc-brand-2) 60%,#db2777);
               -webkit-background-clip:text; background-clip:text; color:transparent;}
    .vc-hero p {color:var(--vc-muted); margin:.5rem auto 0; font-size:1rem;
               max-width:560px;}

    .st-key-example_chips button {height:100%; min-height:4.4rem;
               justify-content:flex-start; align-items:flex-start;
               text-align:left; border-radius:14px; padding:.7rem .95rem;
               background:var(--vc-surface); border:1px solid var(--vc-line);
               box-shadow:0 1px 2px rgba(15,23,42,.04), 0 8px 24px -18px rgba(15,23,42,.25);
               transition:transform .18s, box-shadow .18s, border-color .18s;}
    .st-key-example_chips button:hover {transform:translateY(-2px);
               border-color:#c7cbf7; color:var(--vc-ink);
               box-shadow:0 14px 30px -18px rgba(79,70,229,.45);}
    .st-key-example_chips button > div,
    .st-key-example_chips button > div > span {width:100%;
               justify-content:flex-start;}
    .st-key-example_chips [data-testid="stMarkdownContainer"] {
               width:100%;}
    .st-key-example_chips button p {text-align:left; font-size:.9rem;
               line-height:1.4; white-space:normal; overflow:visible;
               display:block; color:#1e293b; font-weight:500;}
    .st-key-example_chips button p strong {font-size:.66rem; font-weight:700;
               letter-spacing:.1em; color:var(--vc-brand);}
    .st-key-example_chips [data-testid="stMarkdownContainer"].stMarkdownEllipsis {
               overflow:visible; white-space:normal;}

    @media (max-height: 680px) {
        .block-container:has(.vc-hero) {padding-top:2.9rem;}
        .vc-hero {margin:.2rem 0 1rem;}
        .vc-hero .vc-logo {width:38px; height:38px; border-radius:11px;
               font-size:.72rem; margin-bottom:.5rem;}
        .vc-pill {margin-bottom:.45rem;}
        .st-key-example_chips button {min-height:3.9rem; padding:.55rem .85rem;}
        .block-container:has(.vc-hero) [data-testid="stCaptionContainer"] {display:none;}
    }

    /* Chat input: floating card */
    [data-testid="stChatInput"] > div, [data-testid="stChatInput"] {
               border-radius:16px;}
    [data-testid="stChatInput"] {background:var(--vc-surface);
               border:1px solid var(--vc-line);
               box-shadow:0 12px 32px -18px rgba(15,23,42,.35);}
    [data-testid="stChatInput"]:focus-within {border-color:#a5b4fc;
               box-shadow:0 0 0 4px rgba(99,102,241,.12), 0 12px 32px -18px rgba(15,23,42,.35);}
    [data-testid="stChatInput"] > div, [data-testid="stChatInput"] textarea {
               background:var(--vc-surface);}
    [data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] {
               background:transparent;}

    /* Chat bubbles */
    [data-testid="stChatMessage"] {border-radius:16px;}
    [data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {
               background:var(--vc-soft); border:1px solid #e0e3fb;}

    /* Code blocks and expanders */
    [data-testid="stCode"] pre, .stCodeBlock pre {border-radius:12px;}
    [data-testid="stExpander"] details {border-radius:12px; background:var(--vc-surface);}


    /* Thinking line: rotating words + running timer (pure CSS) */
    @property --vc-t {syntax:'<integer>'; initial-value:0; inherits:false;}
    @property --vc-m {syntax:'<integer>'; initial-value:0; inherits:false;}
    .vc-think {display:flex; align-items:center; gap:.55rem; padding:.35rem 0;
               font-size:.98rem; font-weight:600; color:var(--vc-ink);}
    .vc-spark {display:inline-block; width:14px; height:14px; flex:none;
               border-radius:50%; border:2px solid #c7cbf7;
               border-top-color:var(--vc-brand); border-right-color:var(--vc-brand-2);
               animation:vc-spin .8s linear infinite;}
    .vc-word::after {white-space:nowrap;
               background:linear-gradient(90deg,var(--vc-ink) 0%,#8b8fe8 50%,var(--vc-ink) 100%);
               background-size:200% 100%; -webkit-background-clip:text;
               background-clip:text; color:transparent;}
    .vc-timer {color:var(--vc-muted); font-weight:500; font-size:.88rem;
               font-variant-numeric:tabular-nums;
               --vc-m: round(down, var(--vc-t) / 60, 1);
               counter-reset: vcm var(--vc-m) vcs calc(var(--vc-t) - var(--vc-m) * 60);
               animation:vc-clock 3600s linear forwards;
               animation-delay:var(--vc-d, 0s);}
    .vc-timer::before {content:counter(vcm) "m "; font-size:0;
               animation:vc-minutes 3600s step-end forwards;
               animation-delay:var(--vc-d, 0s);}
    .vc-timer::after {content:counter(vcs) "s";}
    @keyframes vc-minutes {0% {font-size:0;} 1.6667% {font-size:.88rem;}
               100% {font-size:.88rem;}}
    .vc-sep {color:var(--vc-muted); font-weight:500;}
    .vc-think-note {color:var(--vc-muted); font-weight:500; font-size:.85rem;}
    .vc-think-note::before {content:"· ";}
    @keyframes vc-clock {from {--vc-t:0;} to {--vc-t:3600;}}
    @keyframes vc-spin {to {transform:rotate(360deg);}}
    @keyframes vc-shimmer {to {background-position:-200% 0;}}
    @media (prefers-reduced-motion: reduce) {
        .vc-spark, .vc-word::after {animation:none !important;}
    }

    /* Project actions row */
    .st-key-project_actions button {border-radius:999px; font-weight:600;}
    </style>
    """,
    unsafe_allow_html=True
)


# ============================================================
# SIDEBAR
# ============================================================

# Light / dark mode: switched in the browser only (streamlit_app/theme.py),
# so toggling never reruns the script and never stops a running generation.
st.sidebar.markdown(DARK_MODE_CSS, unsafe_allow_html=True)

brand_column, theme_column = st.sidebar.columns([3.2, 1.3], vertical_alignment="center", gap="small")

brand_column.markdown(
    '<div class="vc-brand"><div class="vc-logo">PHP</div>'
    '<div>Vibe Coder<small>AI PHP builder</small></div></div>',
    unsafe_allow_html=True
)

with theme_column:
    render_theme_toggle()

st.sidebar.button(
    "＋ New chat",
    use_container_width=True,
    type="primary",
    on_click=start_new_project,
    key="new_project_button"
)

st.sidebar.text_input(
    "Search chats",
    placeholder="🔍 Search chats",
    label_visibility="collapsed",
    key="history_search"
)

# Background generations of this user (filled at the end of the script).
jobs_slot = st.sidebar.container()


# Filled at the end of the script so a project generated
# in this run shows up immediately.
history_container = st.sidebar.container()

st.sidebar.markdown("---")

# The older single-purpose pages, kept for power users.
TOOL_LABELS = {
    "Generate Project": "💬 Chat",
    "Project Workspace": "📁 Project workspace",
    "Understand Code": "🔍 Understand code",
    "Refactor Code": "✏️ Refactor code",
    "Test Project": "🧪 Test project",
}

with st.sidebar.expander(
    "🛠 Tools",
    expanded=st.session_state.get("mode", "Generate Project")
    != "Generate Project"
):

    mode = st.radio(
        "Tools",
        list(TOOL_LABELS),
        format_func=TOOL_LABELS.get,
        key="mode",
        on_change=on_mode_change,
        label_visibility="collapsed"
    )

# Filled at the end of the script so the count is up to date.
usage_placeholder = st.sidebar.empty()


def render_usage_sidebar():

    left = generations_left()

    usage_placeholder.markdown(
        f'<span class="vc-badge" title="Each generation frees up '
        f'{WINDOW_SECONDS // 60} min after use"><b>●</b> '
        f'{left}/{GENERATIONS_PER_WINDOW} generations</span>',
        unsafe_allow_html=True
    )


def _history_group(timestamp):
    """Today / Yesterday / Previous 7 days / Older."""

    try:
        day = datetime.fromisoformat(timestamp).date()
    except Exception:
        return "Older"

    today = datetime.now().date()

    if day == today:
        return "Today"
    if day == today - timedelta(days=1):
        return "Yesterday"
    if day > today - timedelta(days=7):
        return "Previous 7 days"
    return "Older"


def _short(text, limit=34):
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _seen_jobs():
    return st.session_state.setdefault("seen_jobs", set())


def open_finished_job(job_id, project):
    _seen_jobs().add(job_id)
    open_chat(project)


@st.fragment(run_every=2)
def jobs_sidebar():
    """
    Generations of this user that run in the background, refreshed on
    its own every 2 seconds without rerunning the page.
    """

    owner = current_user_id()
    seen = _seen_jobs()
    items = [
        job for job in jobs.for_owner(owner)
        if job.running or (job.state == "done" and job.id not in seen)
        or (job.state == "error" and job.id not in seen)
    ]

    if not items:
        return

    with st.container(key="running_jobs"):
        st.markdown('<div class="vc-group">In progress</div>', unsafe_allow_html=True)

        for job in items:
            active = st.session_state.get("active_job") == job.id

            if job.kind == "edit":
                # A change asked in a project chat: shown in that chat.
                icon = "✏️" if job.running else ("✅" if job.state == "done" else "⚠️")
                label, callback, args = f"{icon} {_short(job.project_name, 26)}", open_finished_job, (job.id, job.project_name)
                help_text = (
                    f"Changing the project: {job.stage}" if job.running
                    else "Change finished. Click to open the chat."
                )
            elif job.running:
                label, callback, args = f"⏳ {_short(job.project_name, 26)}", open_job, (job.id,)
                help_text = f"{job.stage} · {job.elapsed // 60}m {job.elapsed % 60:02d}s"
            elif job.state == "done":
                label, callback, args = f"✅ {_short(job.project, 26)}", open_finished_job, (job.id, job.project)
                help_text = "Ready. Click to open."
            else:
                label, callback, args = f"⚠️ {_short(job.project_name, 26)}", open_job, (job.id,)
                help_text = "Failed. Click to see the error."

            # Inside a fragment a click reruns only the fragment, so the
            # page is switched with a full rerun after the click.
            if st.button(
                label,
                key=f"job_{job.id}",
                help=help_text,
                use_container_width=True,
                type="secondary" if active else "tertiary",
            ):
                callback(*args)
                st.rerun(scope="app")



def render_history_sidebar():
    """One list for projects and explanations, newest first."""

    entries = []

    for item in list_projects_with_history(GENERATED_PROJECTS_DIR):
        entries.append({
            "kind": "project",
            "id": item["project"],
            "label": item["project"],
            "search": f"{item['project']} {item.get('requirement') or ''}",
            "help": (item.get("requirement") or "")[:200] or None,
            "time": item.get("sort_key") or "",
        })

    for record in list_explanations():
        question = record.get("question") or ""
        entries.append({
            "kind": "explanation",
            "id": record["id"],
            "label": question,
            "search": question,
            "help": question[:200] or None,
            "time": record.get("updated_at") or record.get("created_at") or "",
        })

    query = (st.session_state.get("history_search") or "").strip().lower()

    if query:
        entries = [e for e in entries if query in e["search"].lower()]

    entries.sort(key=lambda e: e["time"], reverse=True)

    with history_container:

        if not entries:
            st.caption("No matching chats." if query else "No chats yet.")
            return

        with st.container(key="history_list"):

            current_group = None

            for entry in entries:

                group = _history_group(entry["time"])

                if group != current_group:
                    st.markdown(
                        f'<div class="vc-group">{group}</div>',
                        unsafe_allow_html=True
                    )
                    current_group = group

                if entry["kind"] == "project":
                    active = st.session_state.active_chat == entry["id"]
                    icon, callback = "📦", open_chat
                    key = f"history_{entry['id']}"
                else:
                    active = st.session_state.active_explanation == entry["id"]
                    icon, callback = "💡", open_explanation
                    key = f"explain_{entry['id']}"

                st.button(
                    f"{icon} {_short(entry['label'])}",
                    key=key,
                    help=entry["help"],
                    use_container_width=True,
                    type="secondary" if active else "tertiary",
                    on_click=callback,
                    args=(entry["id"],)
                )


def render_explanation(explanation_id):

    record = load_explanation(
        explanation_id
    )

    if not record:

        st.warning(
            "This explanation no longer exists."
        )

        return

    st.markdown("#### 💡 Explanation")

    with chat_bubble("user"):

        st.markdown(
            record.get("question", "")
        )

    with chat_bubble("assistant"):

        st.markdown(
            record.get("answer", "")
        )

        if record.get("model") and record["model"] != FAQ_MODEL_LABEL:
            st.caption(f"Model: {record['model']}")

    for message in record.get("messages", []):

        with chat_bubble(message["role"]):

            st.markdown(message["content"])

            if message.get("model"):
                st.caption(f"Model: {message['model']}")

    question = st.chat_input(
        "Ask a follow-up question..."
    )

    if not question:
        return

    with chat_bubble("user"):

        st.markdown(question)

    # The whole conversation so far, so "this" / "that example"
    # in the new question makes sense to the model.
    history = [
        {"role": "user", "content": record.get("question", "")},
        {"role": "assistant", "content": record.get("answer", "")},
    ] + list(record.get("messages", []))

    with chat_bubble("assistant"):

        answer = faq_answer(question)

        if answer:

            st.markdown(answer)
            model = None

        else:

            try:

                agent = PHPExplainAgent()

                thinking = st.empty()
                show_thinking(thinking, EXPLAIN_WORDS)

                prompt = agent.build_prompt(question, history=history)

                answer = st.write_stream(
                    stream_with_thinking(agent.explain_stream(prompt), thinking)
                )

            except Exception as e:

                show_error("Error while answering.", e)

                return

            model = agent.model_manager.last_model

        if model:
            st.caption(f"Model: {model}")

    append_explanation_message(explanation_id, "user", question)
    append_explanation_message(
        explanation_id, "assistant", answer, model=model
    )


def project_zip_bytes(project):
    """The whole project as a .zip, built in memory."""

    project_dir = os.path.join(GENERATED_PROJECTS_DIR, project)

    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for relative in get_project_files(project):
            archive.write(
                os.path.join(project_dir, relative),
                arcname=os.path.join(project, relative)
            )

    return buffer.getvalue()


# Questions sent by the action buttons under a project.
PROJECT_ACTIONS = {
    "run": (
        "▶ How to run",
        "How do I run this project step by step? Include the database "
        "setup, configuration and the URL to open."
    ),
    "structure": (
        "🔍 Explain structure",
        "Explain the structure of this project: what each folder and "
        "file does and how a request flows through it."
    ),
    "feature": (
        "✏️ Add a feature",
        "Suggest 3 useful features I could add to this project, and for "
        "each one list which files I would change and how."
    ),
}


def queue_project_question(text):
    st.session_state.pending_question = text


def queue_project_tests():
    st.session_state.pending_tests = True


def render_project_files(project, files):
    """File list on the left, the selected file's code on the right."""

    if not files:
        st.caption("No files found in this project.")
        return

    left, right = st.columns([1, 2.6])

    with left:
        selected = st.radio(
            "Files",
            files,
            key=f"file_pick_{project}",
            label_visibility="collapsed"
        )

    with right:
        st.caption(f"`{selected}`")
        st.code(
            read_project_file(project, selected),
            language=get_language(selected)
        )


def render_project_actions(project):

    with st.container(key="project_actions"):

        columns = st.columns([1.25, 1, 1.3, 1.15, 1])

        try:
            zip_bytes = project_zip_bytes(project)
        except Exception:
            zip_bytes = None

        if zip_bytes:
            columns[0].download_button(
                "📥 Download ZIP",
                data=zip_bytes,
                file_name=f"{project}.zip",
                mime="application/zip",
                type="primary",
                use_container_width=True,
                key=f"zip_{project}"
            )

        for column, (key, (label, question)) in zip(
            columns[1:4], PROJECT_ACTIONS.items()
        ):
            column.button(
                label,
                key=f"action_{key}_{project}",
                use_container_width=True,
                on_click=queue_project_question,
                args=(question,)
            )

        columns[4].button(
            "🧪 Run tests",
            key=f"action_tests_{project}",
            use_container_width=True,
            on_click=queue_project_tests
        )

    render_single_file_download(project)


def render_single_file_download(project):
    """Dropdown under Download ZIP: pick one file and download only it."""

    files = get_project_files(project)

    if not files:
        return

    pick_column, button_column = st.columns([3, 1.25])

    with pick_column:
        selected = st.selectbox(
            "Download a single file",
            files,
            index=None,
            placeholder="Download a single file…",
            key=f"single_file_{project}",
            label_visibility="collapsed"
        )

    with button_column:

        if selected:

            path = os.path.join(GENERATED_PROJECTS_DIR, project, selected)

            try:
                with open(path, "rb") as handle:
                    data = handle.read()
            except OSError:
                data = None

            if data is not None:
                st.download_button(
                    "⬇ Download file",
                    data=data,
                    file_name=os.path.basename(selected),
                    use_container_width=True,
                    key=f"single_file_button_{project}"
                )

        else:
            st.button(
                "⬇ Download file",
                disabled=True,
                use_container_width=True,
                key=f"single_file_disabled_{project}"
            )


def test_report_markdown(report):
    """PHP syntax test results as a chat message."""

    if not report.get("php_available", True):
        return (
            "PHP is not installed on this server, so the syntax test "
            "could not run. Run `php -l <file>` on your computer instead."
        )

    lines = [
        f"### Test results\n"
        f"**{report.get('passed', 0)}** passed, "
        f"**{report.get('failed', 0)}** failed "
        f"(of {report.get('total_files', 0)} PHP files)."
    ]

    for item in report.get("results", []):
        name = os.path.basename(str(item.get("file", "")))
        if item.get("status") == "FAIL":
            lines.append(f"- ❌ `{name}`: {item.get('error')}")
        else:
            lines.append(f"- ✅ `{name}`")

    return "\n".join(lines)


EDIT_WORDS = ["Reading the project", "Finding the cause", "Writing the changes",
              "Testing", "Fixing"]


def start_edit_job(project, project_dir, record, request):
    """
    Starts a change of an existing project, asked in its chat. Returns
    False when the rate limit stops it (a warning is shown).
    """

    owner = current_user_id()

    ok, reason, wait_seconds, slot_token = (
        get_generation_limiter().try_acquire(owner)
    )

    if not ok:
        with chat_bubble("user"):
            st.markdown(request)
        with chat_bubble("assistant"):
            show_limit_warning(reason, wait_seconds)
        return False

    history = list(record.get("messages", []))
    requirement = record.get("requirement")
    api_key = _get_gemini_api_key()

    append_message(record, "user", request)

    def run(job):
        job.on_stage("Loading the project")
        coder = PHPVibeCoder(max_retries=3, api_key=api_key)
        return coder.edit(
            project_dir,
            request,
            history=history,
            requirement=requirement,
            on_progress=job.on_progress,
            on_stage=job.on_stage,
        )

    def on_done(job):
        latest = load_history(project) or record
        append_message(latest, "assistant", edit_result_markdown(job.result))

    def on_error(job):
        get_generation_limiter().release(owner, slot_token)
        latest = load_history(project) or record
        append_message(
            latest, "assistant",
            f"⚠️ Could not change the project: `{job.error}`\n\n"
            "Nothing was changed. Try again, or describe the change differently."
        )

    jobs.start(owner, request, project, None, run, on_done, on_error, kind="edit")

    return True


def edit_result_markdown(result):
    """The chat answer after a change: what changed and the test result."""

    result = result or {}
    parts = [result.get("summary") or "Done."]

    changed = result.get("changed") or []
    deleted = result.get("deleted") or []

    if not changed and not deleted:
        return parts[0]

    if changed:
        parts.append("**Files changed:** " + ", ".join(f"`{name}`" for name in changed))
    if deleted:
        parts.append("**Files removed:** " + ", ".join(f"`{name}`" for name in deleted))

    report = result.get("test_report") or {}

    if result.get("validated"):
        parts.append(
            f"✅ Tested again: {report.get('total_files', 0)} PHP and "
            f"{report.get('asset_files', 0)} JS/CSS/JSON files pass, and every page opens."
        )
    elif report and not report.get("php_available", True):
        parts.append("PHP is not installed here, so the change was not tested.")
    elif report:
        failing = [r for r in report.get("results", []) if r.get("status") == "FAIL"]
        lines = "\n".join(
            f"- `{os.path.basename(r['file'])}`: {str(r.get('error'))[:160]}"
            for r in failing[:5]
        )
        parts.append(f"⚠️ Some checks still fail:\n{lines}\n\nTell me and I will fix them.")

    parts.append("Download the updated project with **📥 Download ZIP** above, and copy the files over your old ones.")

    return "\n\n".join(parts)


@st.fragment(run_every=1)
def edit_status(job_id, thinking_markup):

    job = jobs.get(job_id)

    if job is None or not job.running:
        if job is not None:
            _seen_jobs().add(job_id)
        st.rerun(scope="app")

    st.markdown(thinking_markup, unsafe_allow_html=True)
    st.caption(
        f"{job.stage}…"
        + (f" · {len(job.files)} file(s) written" if job.files else "")
    )

    if job.files:
        st.markdown(" ".join(f"`✓ {name}`" for name in job.files))

    st.caption("You can open other chats meanwhile. The project is updated when this ends.")


def render_chat(project):

    project_dir = os.path.join(GENERATED_PROJECTS_DIR, project)

    if not os.path.isdir(project_dir):
        st.warning(f"Project `{project}` no longer exists.")
        return

    record = get_or_create_history(project, project_dir)

    files = get_project_files(project)

    st.markdown(f"#### 📦 {project}")

    messages = record.get("messages", [])

    def project_panel():
        with st.expander(f"📁 Files ({len(files)})"):
            render_project_files(project, files)
        render_project_actions(project)

    if not messages:
        st.info(
            "This project was generated before chat history existed. "
            "Ask anything about it below."
        )
        project_panel()

    for index, message in enumerate(messages):

        with chat_bubble(message["role"]):

            st.markdown(message["content"])

            # The first answer (the generation summary) carries the
            # files and the action buttons, like the mockup.
            if index == 1 and message["role"] == "assistant":
                project_panel()

    if len(messages) == 1:
        project_panel()

    owner = current_user_id()
    edit_job = next(
        (
            job for job in jobs.for_owner(owner, running_only=True)
            if job.kind == "edit" and job.project_name == project
        ),
        None,
    )

    if edit_job:
        # The change runs in the background; its answer is added to
        # this chat when it ends, even if the user looks elsewhere.
        with chat_bubble("assistant"):
            edit_status(edit_job.id, thinking_html(EDIT_WORDS, "", elapsed=edit_job.elapsed))

    typed = st.chat_input(
        "Wait for the change to finish…" if edit_job
        else f"Ask about {project}, or ask for a change (e.g. \"fix the login page\")…",
        disabled=bool(edit_job),
    )

    # ---------------- Run tests button ----------------
    if not typed and st.session_state.pop("pending_tests", False):

        with chat_bubble("user"):
            st.markdown("🧪 Run tests")

        with chat_bubble("assistant"):
            try:
                with st.spinner("Checking PHP syntax..."):
                    report = PHPTester().test_project(project_dir)
                answer = test_report_markdown(report)
            except Exception as e:
                answer = f"Could not run the tests: `{e}`"
            st.markdown(answer)

        append_message(record, "user", "🧪 Run tests")
        append_message(record, "assistant", answer)
        return

    question = typed or st.session_state.pop("pending_question", None)

    if not question:
        return

    if wants_change(question):
        if start_edit_job(project, project_dir, record, question):
            st.rerun()
        return

    with chat_bubble("user"):
        st.markdown(question)

    earlier_messages = list(messages)

    with chat_bubble("assistant"):

        try:

            agent = PHPCodeUnderstandingAgent()

            thinking = st.empty()
            show_thinking(thinking, ["Reading the project", "Following the code",
                                     "Connecting the dots", "Writing the answer"])

            prompt = agent.build_prompt(
                project_path=project_dir,
                question=question,
                history=earlier_messages,
                requirement=record.get("requirement")
            )

            answer = st.write_stream(
                stream_with_thinking(agent.ask_stream(prompt), thinking)
            )

        except Exception as e:

            show_error("Error while answering.", e)

            return

        model = agent.model_manager.last_model

        if model:
            st.caption(f"Model: {model}")

    append_message(record, "user", question)
    append_message(record, "assistant", answer)


# ============================================================
# HOME: one chat box for questions and new projects
# ============================================================

# (label shown on the card, prompt that is sent)
EXAMPLE_PROMPTS = [
    ("WEBSITE", "Product website with catalog & admin",
     "Create a product website for VoltEdge, a company that makes "
     "solar inverters, lithium batteries and EV chargers for homes and "
     "businesses in India. Main goal: dealer and installation "
     "inquiries."),
    ("BUILD", "Login & register system with MySQL and sessions",
     "Create a PHP login and registration system with MySQL, "
     "password hashing and sessions."),
    ("BUILD", "REST API for products with CRUD using PDO",
     "Create a REST API in PHP for products with CRUD operations "
     "using PDO."),
    ("EXPLAIN", "PDO kya hai aur mysqli se safe kyun hai?",
     "PDO kya hai aur mysqli se safe kyun hai?"),
    ("EXPLAIN", "Sessions vs cookies in PHP",
     "Explain sessions vs cookies in PHP."),
    ("EXPLAIN", "How does password_hash() work?",
     "How does password_hash() and password_verify() work?"),
]

ATTACHMENT_TYPES = [
    "png", "jpg", "jpeg", "webp", "gif",
    "txt", "md", "php", "html", "css", "js", "json", "sql",
    "csv", "xml", "pdf", "docx",
]


def queue_prompt(prompt):
    st.session_state.pending_prompt = prompt


# Shown as the "model" of answers that came from agents/faq.py.
FAQ_MODEL_LABEL = "built-in FAQ (no AI call)"


def faq_answer(question):
    """Answer from the built-in FAQ about this app, or None (no LLM)."""

    try:
        return answer_faq(
            question,
            per_user=GENERATIONS_PER_WINDOW,
            window=WINDOW_SECONDS // 60,
            global_limit=GLOBAL_GENERATIONS_PER_HOUR,
        )
    except Exception as e:
        print(f"FAQ lookup failed: {e}")
        return None


def attachment_from_chat_input(value):
    """Save the file sent with the chat box, in the old upload format."""

    files = getattr(value, "files", None) or []

    if not files:
        return None

    uploaded = files[0]

    path = save_uploaded_file(uploaded)

    return {
        "name": uploaded.name,
        "path": path,
        "type": (
            "photo"
            if (uploaded.type or "").startswith("image/")
            else "file"
        ),
        "size": uploaded.size,
    }


def show_limit_warning(reason, wait_seconds):

    if reason == "global":
        st.warning(
            "The app has reached its generation limit for this hour "
            "(shared by all users). Try again in about "
            f"{format_wait(wait_seconds)}. Explanations still work."
        )
    else:
        st.warning(
            f"You've used all {GENERATIONS_PER_WINDOW} free generations "
            f"for now. Try again in about {format_wait(wait_seconds)}. "
            "Explanations still work."
        )


def handle_request(requirement, attachment=None):
    """
    Answer a question or build a project, shown as a chat.
    Returns True when the finished chat should be opened (rerun).
    """

    with chat_bubble("user"):

        st.markdown(requirement)

        if attachment:
            icon = "🖼️" if attachment["type"] == "photo" else "📎"
            st.caption(
                f"{icon} {attachment['name']} • "
                f"{format_file_size(attachment['size'])}"
            )

    # ---------------- question about this app: no LLM ----------------
    answer = None if attachment else faq_answer(requirement)

    if answer:

        with chat_bubble("assistant"):
            st.markdown(answer)

        try:
            explanation_id = save_explanation(
                requirement, answer, FAQ_MODEL_LABEL
            )
        except Exception as e:
            st.caption(f"Could not save this answer: {e}")
            return False

        open_explanation(explanation_id)
        return True

    # ---------------- explanation ----------------
    if detect_request_type(requirement, "Auto") == EXPLAIN:

        with chat_bubble("assistant"):
            explanation_id = show_explanation(requirement)

        if explanation_id:
            open_explanation(explanation_id)
            return True

        return False

    # ---------------- new project ----------------
    ok, reason, wait_seconds, slot_token = (
        get_generation_limiter().try_acquire(current_user_id())
    )

    if not ok:
        with chat_bubble("assistant"):
            show_limit_warning(reason, wait_seconds)
        return False

    project_name = make_project_name(requirement)
    owner = current_user_id()

    # The key is read here (script thread, where st.secrets is set up);
    # the generator itself is built inside the job because loading its
    # knowledge base takes a few seconds and must not block the page.
    api_key = _get_gemini_api_key()

    def run(job):
        job.on_stage("Loading the PHP knowledge base")
        coder = PHPVibeCoder(max_retries=3, api_key=api_key)
        return coder.run(
            requirement=requirement,
            project_name=project_name,
            attachment_path=(attachment or {}).get("path"),
            attachment_type=(attachment or {}).get("type"),
            on_progress=job.on_progress,
            on_stage=job.on_stage,
        )

    def on_done(job):
        create_history(
            project=job.project,
            requirement=requirement,
            summary=build_generation_summary(
                job.result,
                get_project_files(job.project)
            ),
            model=job.result.get("model")
        )

    def on_error(job):
        # Failed runs do not use up a generation.
        get_generation_limiter().release(owner, slot_token)

    job = jobs.start(owner, requirement, project_name, attachment, run, on_done, on_error)

    # Show the job's page. It keeps running if the user opens another chat.
    open_job(job.id)

    return True


def job_progress_value(job):
    """Rough progress: the real total is unknown."""

    stage = job.stage.lower()

    if stage.startswith("saving") or stage.startswith("all checks"):
        return 95
    if stage.startswith("found problems") or stage.startswith("re-testing"):
        return 88
    if stage.startswith("testing"):
        return 80
    if job.files:
        return min(15 + len(job.files) * 5, 72)
    return 10


def render_job(job_id):
    """
    Page of a generation that runs in the background. It only reads
    the job's state, so the user can open other chats meanwhile.
    """

    job = jobs.get(job_id)

    if job is None:
        st.info("This generation is no longer available. Open the project from the history.")
        st.session_state.active_job = None
        return

    with chat_bubble("user"):

        st.markdown(job.requirement)

        if job.attachment:
            icon = "🖼️" if job.attachment["type"] == "photo" else "📎"
            st.caption(
                f"{icon} {job.attachment['name']} • "
                f"{format_file_size(job.attachment['size'])}"
            )

    # Fixed for this page view so the animated line is not redrawn every
    # second (that would restart its animation).
    thinking_markup = thinking_html(
        BUILD_WORDS,
        "using your attachment" if job.attachment else "",
        elapsed=job.elapsed,
    )

    with chat_bubble("assistant"):
        job_status(job_id, thinking_markup)


@st.fragment(run_every=1)
def job_status(job_id, thinking_markup):

    job = jobs.get(job_id)

    if job is None:
        return

    if job.state in ("done", "error"):
        _seen_jobs().add(job_id)

    if job.state == "done":
        st.session_state.generation_response = job.result
        st.session_state.current_project = job.project
        if st.session_state.get("active_job") == job_id:
            open_chat(job.project)
        st.rerun(scope="app")

    if job.state == "error":
        show_error("Error while running Vibe Coder.", job.error)
        if st.button("Start a new chat", key=f"job_err_{job_id}"):
            start_new_project()
            st.rerun(scope="app")
        return

    st.markdown(thinking_markup, unsafe_allow_html=True)
    st.caption(
        f"{job.stage}…"
        + (f" · {len(job.files)} file(s) written" if job.files else "")
    )
    st.progress(job_progress_value(job))

    if job.files and job.stage.startswith("Writing "):
        st.markdown(
            " ".join(f"`✓ {name}`" for name in job.files[:-1])
            + f" `⏳ {job.current_file}`"
        )
        st.code(
            job.code_tail[-LIVE_PREVIEW_TAIL_CHARS:],
            language=get_language(job.current_file or "")
        )
    elif job.files:
        st.markdown(" ".join(f"`✓ {name}`" for name in job.files))

    st.caption("You can open other chats meanwhile. This keeps running.")


def render_home():

    value = st.chat_input(
        "Ask a PHP question or describe a project…",
        accept_file=True,
        file_type=ATTACHMENT_TYPES,
        key="home_input"
    )

    prompt, attachment = None, None

    if value:
        prompt = (getattr(value, "text", None) or "").strip()

        try:
            attachment = attachment_from_chat_input(value)
        except Exception as e:
            st.error(f"Could not save the attachment: {e}")

        if attachment and not prompt:
            prompt = "Create a PHP project based on the attached file."

    else:
        prompt = (st.session_state.pop("pending_prompt", None) or "").strip()

    if prompt:

        if handle_request(prompt, attachment):
            st.rerun()

        return

    # ---------------- empty state ----------------
    st.markdown(
        '<div class="vc-hero"><div class="vc-logo">PHP</div>'
        '<div class="vc-pill"><span>New</span>Product websites, apps '
        "and APIs</div>"
        "<h1>Build PHP projects <em>just by describing them</em></h1>"
        "<p>Describe a website, app or API to generate a tested "
        "project, or ask any PHP question.</p></div>",
        unsafe_allow_html=True
    )

    with st.container(key="example_chips"):

        for row in range(0, len(EXAMPLE_PROMPTS), 3):

            columns = st.columns(3)

            for column, (kind, label, prompt_text) in zip(
                columns, EXAMPLE_PROMPTS[row:row + 3]
            ):

                column.button(
                    f"**{kind}**  \n{label}",
                    key=f"example_{row}_{label}",
                    use_container_width=True,
                    on_click=queue_prompt,
                    args=(prompt_text,)
                )

    st.caption(
        "Projects open as a chat — keep asking questions about them. "
        "Attach a file or screenshot with the ＋ in the box."
    )


# ============================================================
# CHAT FOR A PROJECT FROM HISTORY
# ============================================================

if st.session_state.get("active_job"):

    render_job(st.session_state.active_job)


elif st.session_state.active_explanation:

    render_explanation(
        st.session_state.active_explanation
    )


elif st.session_state.active_chat:

    render_chat(
        st.session_state.active_chat
    )


# ============================================================
# 1. GENERATE PROJECT
# ============================================================

elif mode == "Generate Project":

    render_home()


# ============================================================
# 2. PROJECT WORKSPACE
# ============================================================

elif mode == "Project Workspace":

    st.header(
        "Project Workspace"
    )

    project = select_project(
        "Select Project"
    )

    if project:

        files = get_project_files(
            project
        )

        if files:

            left, right = st.columns(
                [1, 3]
            )

            with left:

                st.subheader(
                    "Files"
                )

                selected_file = st.selectbox(
                    "Open File",
                    files
                )

            with right:

                st.subheader(
                    selected_file
                )

                content = read_project_file(
                    project,
                    selected_file
                )

                st.code(
                    content,
                    language=get_language(
                        selected_file
                    )
                )

        else:

            st.warning(
                "No files found in this project."
            )


# ============================================================
# 3. UNDERSTAND CODE
# ============================================================

elif mode == "Understand Code":

    st.header(
        "Understand PHP Code"
    )

    project = select_project(
        "Select Project"
    )

    if project:

        st.write(
            f"Selected Project: **{project}**"
        )

        question = st.text_area(
            "What do you want to understand?",
            height=130,
            placeholder="Ask a question about this PHP project..."
        )

        understand = st.button(
            "Understand Project",
            type="primary",
            use_container_width=True
        )

        if understand:

            if not question.strip():

                st.warning(
                    "Please enter a question."
                )

            else:

                with st.spinner(
                    "Analyzing project and retrieving PHP knowledge..."
                ):

                    try:

                        agent = PHPCodeUnderstandingAgent()

                        answer = agent.ask(
                            project_path=os.path.join(
                                GENERATED_PROJECTS_DIR,
                                project
                            ),
                            question=question
                        )

                        st.session_state.understanding_answer = answer

                    except Exception as e:

                        show_error(
                            "Error while understanding project.",
                            e
                        )

        if st.session_state.understanding_answer:

            st.subheader(
                "Code Understanding"
            )

            st.markdown(
                st.session_state.understanding_answer
            )


# ============================================================
# 4. REFACTOR CODE
# ============================================================

elif mode == "Refactor Code":

    st.header(
        "Refactor PHP Code"
    )

    project = select_project(
        "Select Project"
    )

    if project:

        files = get_project_files(
            project
        )

        php_files = [
            file
            for file in files
            if file.lower().endswith(
                ".php"
            )
        ]

        if not php_files:

            st.warning(
                "No PHP files found in this project."
            )

        else:

            selected_file = st.selectbox(
                "Select PHP File",
                php_files
            )

            instruction = st.text_area(
                "Refactoring Instruction",
                height=120,
                placeholder="Describe how you want this code refactored..."
            )

            refactor = st.button(
                "Refactor Code",
                type="primary",
                use_container_width=True
            )

            if refactor and not instruction.strip():

                st.warning(
                    "Please describe how you want this code refactored."
                )

            elif refactor:

                file_path = os.path.join(
                    GENERATED_PROJECTS_DIR,
                    project,
                    selected_file
                )

                try:

                    with st.spinner(
                        "Refactoring code with Gemini..."
                    ):

                        agent = PHPRefactorAgent()

                        refactored_code = agent.refactor_file(
                            project_path=os.path.join(
                                GENERATED_PROJECTS_DIR,
                                project
                            ),
                            file_path=file_path,
                            instructions=instruction
                        )

                        agent.write_refactored_file(
                            file_path,
                            refactored_code
                        )

                    st.success(
                        "Refactoring completed successfully."
                    )

                    updated_code = read_project_file(
                        project,
                        selected_file
                    )

                    st.subheader(
                        "Updated Code"
                    )

                    st.code(
                        updated_code,
                        language="php"
                    )

                except Exception as e:

                    show_error(
                        "Error while refactoring.",
                        e
                    )


# ============================================================
# 5. TEST PROJECT
# ============================================================

elif mode == "Test Project":

    st.header(
        "Test PHP Project"
    )

    project = select_project(
        "Select Project"
    )

    if project:

        st.write(
            f"Selected Project: **{project}**"
        )

        test = st.button(
            "Run PHP Tests",
            type="primary",
            use_container_width=True
        )

        if test:

            project_path = os.path.join(
                GENERATED_PROJECTS_DIR,
                project
            )

            with st.spinner(
                "Running PHP syntax validation..."
            ):

                try:

                    tester = PHPTester()

                    result = tester.test_project(
                        project_path
                    )

                    st.session_state.last_test_result = result

                except Exception as e:

                    show_error(
                        "Error while testing project.",
                        e
                    )

        display_test_result(
            st.session_state.last_test_result
        )


with jobs_slot:
    jobs_sidebar()

render_history_sidebar()

render_usage_sidebar()