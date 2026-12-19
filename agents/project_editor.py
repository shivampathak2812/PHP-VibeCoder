"""
Changes to an existing project, asked in its chat.

The project chat used to only answer questions: "fix the 3D view" or
"add a contact page" got an explanation, and the user had to start a
new chat (a new project) to get the change. Here the request goes to
the model together with the whole project and the conversation so far;
it returns only the files it changes. PHPVibeCoder.edit() writes them
and runs the same tests and fixes as a new generation, so the
project's ZIP is updated in place.

wants_change() decides, without an AI call, whether a chat message
asks for a change or is only a question.
"""

import re
from pathlib import Path

# Whole project in the prompt, up to this size (Gemini reads ~1M tokens).
MAX_PROJECT_CHARS = 600_000
MAX_HISTORY_MESSAGES = 10
MAX_MESSAGE_CHARS = 3000

TEXT_SUFFIXES = {
    ".php", ".sql", ".css", ".js", ".mjs", ".html", ".htm", ".json",
    ".md", ".txt", ".xml", ".htaccess", ".ini", ".yml", ".yaml",
}
SKIP_DIRS = {"vendor", "node_modules", ".git", "uploads"}

# English and Hinglish words that ask for a change.
CHANGE_WORDS = re.compile(
    r"\b("
    r"fix|fixed|change|update|add|remove|delete|replace|rename|move|"
    r"implement|improve|redesign|rewrite|refactor|convert|make|build|"
    r"create|set|enable|disable|increase|decrease|resize|"
    r"kar\s*do|kardo|krdo|kr\s*do|karo|kro|kar\s*de|krde|kr\s*de|"
    r"karna\s+hai|krna\s+hai|kijiye|kariye|"
    r"badlo|badal|badla|hatao|hata\s*do|hatado|htao|daalo|dalo|daal\s*do|"
    r"lagao|laga\s*do|lgao|banao|bana\s*do|bnao|bna\s*do|"
    r"theek|thik|sahi\s+kar|sahi\s+kr|chahiye|chaiye|chahie"
    r")\b",
    re.IGNORECASE,
)

# Pure questions: explanation only, nothing to change.
QUESTION_START = re.compile(
    r"^\s*(what|why|how|where|which|who|explain|describe|tell me|"
    r"kya|kyu|kyun|kyon|kaise|kaha|kahan|kaun|samjhao|samjha|batao|bta)\b",
    re.IGNORECASE,
)

EDIT_INSTRUCTIONS = """
You are an expert PHP 8.x, JavaScript and CSS developer working on an
EXISTING project (every file is shown below). The user and an
assistant have been talking about it in a chat; the user's latest
message asks for a change.

DO THIS:
- Make the change the latest message asks for, using the conversation
  for context ("it", "that page", "the error above" refer to it).
- When the user reports a bug ("not working", "blank screen", an error
  message), find its cause in the files and fix it.
- Output ONLY the files you add or change, each one COMPLETE from its
  first to its last line. Files you do not output stay exactly as
  they are, so never output a file shortened or with "..." in it.
- To remove a file write a line: DELETE: path/of/file
- Keep the project's structure, style, database and security rules:
  prepared statements, password_hash, CSRF tokens, escaped output.
- Paths are relative to the project folder, exactly as listed.
- If the message only asks a question and nothing has to change,
  write the answer under ANSWER and output no files.

OUTPUT FORMAT (follow exactly):

CHANGES
2-4 short sentences for the user: what you changed and why, in the
language the user writes in (Hinglish if they write Hinglish).

FILES
FILE: path/of/changed_or_new_file.ext
```language
<complete code>
```

DELETE: path/of/removed_file   (only if needed)
"""


def wants_change(message):
    """True when a chat message asks to change the project."""

    text = (message or "").strip()

    if not text:
        return False

    has_change_word = bool(CHANGE_WORDS.search(text))

    if not has_change_word:
        return False

    # "why does X not work, fix it" is a change; "how do I add a page?"
    # (a question that only mentions a change word) is not.
    if QUESTION_START.match(text) and text.rstrip().endswith("?"):
        return False

    return True


def project_files(project_dir):
    root = Path(project_dir)
    found = []

    for path in sorted(root.rglob("*")):

        if not path.is_file():
            continue

        rel = path.relative_to(root)

        if any(part in SKIP_DIRS for part in rel.parts):
            continue

        if path.suffix.lower() in TEXT_SUFFIXES or path.name.lower() == ".htaccess":
            found.append(path)

    return found


def project_text(project_dir):
    """Every text file as a FILE block (minified files only listed)."""

    root = Path(project_dir)
    blocks, listed = [], []
    total = 0

    for path in project_files(root):

        relative = path.relative_to(root).as_posix()
        content = path.read_text(encoding="utf-8", errors="replace")

        if ".min." in path.name or total + len(content) > MAX_PROJECT_CHARS:
            listed.append(relative)
            continue

        total += len(content)
        language = path.suffix.lstrip(".") or "text"
        blocks.append(f"FILE: {relative}\n```{language}\n{content}\n```")

    if listed:
        blocks.append(
            "OTHER FILES (not shown; do not output them):\n"
            + "\n".join(f"- {name}" for name in listed)
        )

    return "\n\n".join(blocks)


def history_text(history):
    lines = []

    for message in (history or [])[-MAX_HISTORY_MESSAGES:]:
        role = "USER" if message.get("role") == "user" else "ASSISTANT"
        content = (message.get("content") or "")[:MAX_MESSAGE_CHARS]
        lines.append(f"{role}: {content}")

    return "\n\n".join(lines) or "(no earlier messages)"


def build_edit_prompt(project_dir, request, history=None, requirement=None):
    return (
        EDIT_INSTRUCTIONS
        + f"\nTHE PROJECT WAS FIRST CREATED FOR:\n{requirement or '(unknown)'}\n"
        + f"\nPROJECT FILES:\n{project_text(project_dir)}\n"
        + f"\nCONVERSATION SO FAR:\n{history_text(history)}\n"
        + f"\nLATEST MESSAGE (do this):\n{request}\n"
    )


def summary_of(response):
    """The CHANGES / ANSWER text of the model's answer, for the chat."""

    text = response.split("\nFILES", 1)[0]
    text = re.split(r"^FILE:", text, maxsplit=1, flags=re.MULTILINE)[0]
    text = re.sub(r"^\s*(CHANGES|ANSWER)\s*:?\s*$", "", text, flags=re.MULTILINE)

    return text.strip()
