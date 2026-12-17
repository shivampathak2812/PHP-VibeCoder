"""
Light / dark mode that never reruns the app.

Streamlit reruns the whole script when a widget changes, and a rerun
stops whatever is running (for example a project generation). So the
switch is a tiny HTML component instead of st.toggle: its JavaScript
adds or removes the class "vc-dark" on the page's <html> element and
remembers the choice in localStorage. The dark styles below only apply
under html.vc-dark, so they can stay on the page all the time.

?theme=dark or ?theme=light in the URL sets the mode on load.
"""

import re

import streamlit.components.v1 as components


_RAW_DARK_CSS = r"""
:root {--vc-ink:#e7e9f3; --vc-muted:#99a2b6; --vc-line:#272c3d;
       --vc-soft:#22264a; --vc-surface:#161a26; --vc-page:#0d1017;}
.stApp, [data-testid="stAppViewContainer"] {background:var(--vc-page); color:var(--vc-ink);}
[data-testid="stAppViewContainer"] > .main, .stMain {
    background:
      radial-gradient(900px 420px at 50% -120px, rgba(99,102,241,.22), transparent 70%),
      radial-gradient(600px 300px at 100% 0, rgba(168,85,247,.14), transparent 70%),
      var(--vc-page);}
[data-testid="stHeader"] {background:rgba(13,16,23,.78);}
[data-testid="stHeader"] button, [data-testid="stHeader"] a,
[data-testid="stToolbar"] * {color:var(--vc-ink);}
[data-testid="stSidebar"], [data-testid="stSidebar"] > div {background:#11141d;}
[data-testid="stSidebar"] {border-right-color:var(--vc-line);}

[data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li, [data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2, [data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4, [data-testid="stMarkdownContainer"] strong,
[data-testid="stMarkdownContainer"] td, [data-testid="stMarkdownContainer"] th,
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p,
label, [data-testid="stHeading"], h1, h2, h3, h4 {color:var(--vc-ink);}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {color:var(--vc-muted);}
[data-testid="stMarkdownContainer"] a {color:#a5b4fc;}
[data-testid="stMarkdownContainer"] table, [data-testid="stMarkdownContainer"] td,
[data-testid="stMarkdownContainer"] th {border-color:var(--vc-line);}
[data-testid="stMarkdownContainer"] code {background:#1d2233; color:#e9d5ff;}
hr {border-color:var(--vc-line);}

/* Home */
.vc-hero h1 {color:var(--vc-ink);}
.vc-hero h1 em {color:transparent;
    background:linear-gradient(100deg,#818cf8,#a78bfa 60%,#f472b6);
    -webkit-background-clip:text; background-clip:text;}
.vc-hero p {color:var(--vc-muted);}
.vc-pill {color:#c7cbe0; box-shadow:none;}
.vc-pill span {background:var(--vc-soft); color:#a5b4fc;}
.vc-brand, .vc-brand div {color:var(--vc-ink);}
.vc-badge {color:#c7cbe0; box-shadow:none;}
.st-key-example_chips button {box-shadow:0 1px 0 rgba(255,255,255,.02), 0 10px 30px -20px rgba(0,0,0,.9);}
.st-key-example_chips button p {color:#dde1ee;}
.st-key-example_chips button p strong {color:#a5b4fc;}
.st-key-example_chips button:hover {border-color:#4f46e5;
    box-shadow:0 14px 34px -18px rgba(99,102,241,.6);}

/* Sidebar history */
:is(.st-key-history_list, .st-key-running_jobs) button {color:#c3c8d8;}
:is(.st-key-history_list, .st-key-running_jobs) button:hover {color:var(--vc-ink); box-shadow:none;}
:is(.st-key-history_list, .st-key-running_jobs) button[kind="primary"],
:is(.st-key-history_list, .st-key-running_jobs) button[data-testid="stBaseButton-primary"] {
    background:var(--vc-soft); color:#c7d2fe; border-color:#34397a;}
.vc-group {color:#6b7488;}

/* Inputs, selects, buttons */
[data-baseweb="input"], [data-baseweb="input"] > div, [data-baseweb="base-input"],
[data-baseweb="textarea"], [data-baseweb="select"] > div,
.stTextInput input, .stTextArea textarea, [data-testid="stChatInputTextArea"],
[data-testid="stChatInput"] textarea {
    background:var(--vc-surface) !important; color:var(--vc-ink) !important;
    border-color:var(--vc-line) !important;}
input::placeholder, textarea::placeholder {color:#6b7488 !important;}
[data-testid="stChatInput"] {box-shadow:0 14px 34px -18px rgba(0,0,0,.9);}
[data-testid="stChatInput"] button {background:#262b3d; color:var(--vc-ink);}
[data-testid="stBaseButton-secondary"], button[kind="secondary"],
[data-testid="stDownloadButton"] button[kind="secondary"],
[data-testid="stPopover"] button {
    background:var(--vc-surface); color:var(--vc-ink);
    border-color:var(--vc-line) !important;}
[data-testid="stTextInputRootElement"] {background:var(--vc-surface) !important;
    border-color:var(--vc-line) !important;}
[data-testid="stSelectbox"] div {background-color:var(--vc-surface) !important;
    border-color:var(--vc-line) !important; color:var(--vc-ink);}
[data-testid="stSelectbox"] svg {fill:var(--vc-muted);}
[data-testid="stChatInput"], [data-testid="stChatInput"] > div {
    border-color:var(--vc-line) !important;}
[data-testid="stRadioOption"]:not(:has(input:checked)) > div > div:first-child,
[data-testid="stRadioOption"]:not(:has(input:checked)) > div > div:first-child > div {
    background-color:#232838 !important; border-color:#3a4058 !important;}
[data-testid="stSidebar"], [data-testid="stSidebarContent"] {
    border-right:1px solid var(--vc-line) !important; box-shadow:none !important;}
[data-testid="stSidebarResizeHandle"], [data-testid="stSidebarResizeHandle"] *,
[data-testid="stSidebarResizeHandle"]::before, [data-testid="stSidebarResizeHandle"]::after {
    background:transparent !important; border-color:transparent !important;
    box-shadow:none !important;}
[data-testid="stCaptionContainer"] code {background:#1d2233; color:#c7cbe0;}
[data-baseweb="tooltip"], [data-baseweb="tooltip"] div, [data-testid="stTooltipContent"] {
    background:#1d2233 !important; color:var(--vc-ink) !important;}
[data-testid="stBaseButton-secondary"]:hover, button[kind="secondary"]:hover {
    border-color:#6366f1; color:#c7d2fe;}
[data-baseweb="popover"] ul, [data-baseweb="popover"] li,
[data-baseweb="menu"], [role="listbox"] {background:var(--vc-surface); color:var(--vc-ink);}
[data-baseweb="popover"] li:hover {background:#22273a;}

/* Chat, expanders, alerts, code */
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {
    background:var(--vc-soft); border-color:#30356b;}
[data-testid="stChatMessageAvatarUser"], [data-testid="stChatMessageAvatarAssistant"] {
    background:#1d2233;}
[data-testid="stExpander"] details, [data-testid="stExpanderDetails"] {
    border-color:var(--vc-line) !important;}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * {color:var(--vc-ink);}
[data-testid="stExpander"] summary:hover {background:#1b2030;}
[data-testid="stAlert"] > div, [data-testid="stAlertContainer"] {
    background:rgba(99,102,241,.14); color:#dbe0ff;}
[data-testid="stAlert"] p {color:#dbe0ff;}
[data-testid="stCode"] pre, [data-testid="stCode"] > div, .stCodeBlock pre, pre {
    background:#0f1320 !important; border-color:var(--vc-line);}
[data-testid="stCode"] pre {border:1px solid var(--vc-line);}
[data-testid="stCode"] code, pre code {color:#e5e7eb;}
[data-testid="stCode"] code span {filter:brightness(1.55) saturate(1.1);}
[data-testid="stProgress"] > div > div {background:#232838;}
.vc-spark {border-color:#2c3150; border-top-color:#818cf8; border-right-color:#a78bfa;}
.vc-word::after {background-image:linear-gradient(90deg,#e7e9f3 0%,#a5b4fc 50%,#e7e9f3 100%);}

/* Toggle */
[data-testid="stCheckbox"] label p, .stToggle p {color:var(--vc-ink);}
"""


def _scope(css, prefix="html.vc-dark"):
    """Prefixes every selector so the rules apply only in dark mode."""

    out = []
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        selectors, body = match.group(1).strip(), match.group(2)
        comment = ""
        if selectors.startswith("/*"):
            end = selectors.index("*/") + 2
            comment, selectors = selectors[:end], selectors[end:].strip()
        scoped = []
        for sel in selectors.split(","):
            sel = sel.strip()
            if not sel:
                continue
            if sel == ":root":
                scoped.append(prefix)
            else:
                scoped.append(f"{prefix} {sel}")
        out.append(f"{comment}\n{', '.join(scoped)} {{{body}}}")
    return "\n".join(out)


DARK_MODE_CSS = "<style>\n" + _scope(_RAW_DARK_CSS) + "\n</style>"


_TOGGLE_HTML = """
<!DOCTYPE html>
<html><head><style>
  html, body {margin:0; padding:0; background:transparent; overflow:hidden;
              font-family: Inter, system-ui, sans-serif;}
  button {all:unset; cursor:pointer; display:flex; align-items:center; gap:4px;
          margin:3px 0 0 auto; padding:2px; border-radius:999px; box-sizing:border-box;}
  body {display:flex; justify-content:flex-end;}
  button:focus-visible {outline:2px solid #818cf8; outline-offset:2px;}
  .track {width:34px; height:20px; border-radius:999px; background:#d7dbe8;
          position:relative; transition:background .2s;}
  .knob {position:absolute; top:2px; left:2px; width:16px; height:16px;
         border-radius:50%; background:#fff; box-shadow:0 1px 3px rgba(0,0,0,.3);
         transition:transform .2s;}
  .icon {font-size:15px; line-height:1;}
  .dark .track {background:#6366f1;}
  .dark .knob {transform:translateX(14px);}
</style></head>
<body>
<button id="t" type="button" role="switch" aria-checked="false"
        aria-label="Dark mode" title="Dark mode">
  <span class="track"><span class="knob"></span></span><span class="icon">🌙</span>
</button>
<script>
(function () {
  var doc, btn = document.getElementById("t");
  try { doc = window.parent.document; } catch (e) { doc = null; }
  if (!doc) { btn.style.display = "none"; return; }

  function saved() {
    try {
      var q = new URLSearchParams(window.parent.location.search).get("theme");
      if (q === "dark" || q === "light") return q;
      return window.parent.localStorage.getItem("vc-theme") || "light";
    } catch (e) { return "light"; }
  }

  function apply(mode, store) {
    var dark = mode === "dark";
    doc.documentElement.classList.toggle("vc-dark", dark);
    document.body.classList.toggle("dark", dark);
    btn.setAttribute("aria-checked", dark ? "true" : "false");
    btn.querySelector(".icon").textContent = dark ? "☀️" : "🌙";
    btn.title = dark ? "Light mode" : "Dark mode";
    if (store) {
      try { window.parent.localStorage.setItem("vc-theme", mode); } catch (e) {}
      try {
        var url = new URL(window.parent.location.href);
        if (dark) url.searchParams.set("theme", "dark");
        else url.searchParams.delete("theme");
        window.parent.history.replaceState(window.parent.history.state, "", url);
      } catch (e) {}
    }
  }

  apply(saved(), false);
  btn.addEventListener("click", function () {
    apply(doc.documentElement.classList.contains("vc-dark") ? "light" : "dark", true);
  });
})();
</script>
</body></html>
"""


def render_theme_toggle():
    """The switch. Clicking it changes only the browser page, no rerun."""

    components.html(_TOGGLE_HTML, height=30)
