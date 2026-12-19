"""
Checks for the non-PHP files of a project (JavaScript, CSS, JSON) and
detection of files that were cut off.

php -l only checks PHP. A model answer can stop in the middle of a file
when it reaches its output limit (big projects); the last file is then
written half-finished. A cut-off .js file broke a whole 3D project
("UniverseEngine is not defined") while every PHP check passed.

- JavaScript: `node --check` when Node.js is installed, otherwise a
  bracket/string scanner that finds code that ends with open brackets.
- CSS: balanced braces and no unfinished comment.
- JSON: json.loads.
- is_truncated(): tells a cut-off file (to be completed) from an
  ordinary error (to be fixed by the debug step).
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

CODE_SUFFIXES = {".js", ".mjs", ".css", ".json"}
SKIP_DIRS = {"vendor", "node_modules", ".git", "uploads"}
MAX_CHECK_BYTES = 2_000_000

TRUNCATION_MARKERS = (
    "unexpected end of file",       # php -l
    "unexpected end of input",      # node --check
    "unterminated",                 # node: string / template / comment
    "file is cut off",              # scanner below
)


def code_files(project_dir):
    """JS / CSS / JSON files written for the project (no vendor code)."""

    root = Path(project_dir)
    found = []

    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in CODE_SUFFIXES:
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.name.endswith(".min.js") or path.name.endswith(".min.css"):
            continue
        if path.stat().st_size > MAX_CHECK_BYTES:
            continue
        found.append(path)

    return found


def _regex_can_start(code, i):
    j = i - 1
    while j >= 0 and code[j] in " \t\r\n":
        j -= 1
    if j < 0:
        return True
    if code[j] in "(,=:[!&|?{};+-*%<>~^":
        return True
    word = re.search(r"([A-Za-z_$]+)$", code[max(0, j - 10):j + 1])
    return bool(word and word.group(1) in ("return", "typeof", "case", "in", "of", "yield"))


def _scan_brackets(code, kind):
    """
    Walks the code once, skipping strings and comments, and returns
    (problem, line) or (None, None). kind is "js" or "css".
    """

    stack = []
    line = 1
    i = 0
    n = len(code)
    pairs = {")": "(", "]": "[", "}": "{"}
    opening = "([{" if kind == "js" else "{"
    closing = ")]}" if kind == "js" else "}"

    while i < n:
        ch = code[i]

        if ch == "\n":
            line += 1
            i += 1
            continue

        # Comments
        if ch == "/" and i + 1 < n and code[i + 1] == "*":
            end = code.find("*/", i + 2)
            if end < 0:
                return "file is cut off inside a /* comment */", line
            line += code.count("\n", i, end)
            i = end + 2
            continue

        if kind == "js" and ch == "/" and i + 1 < n and code[i + 1] == "/":
            end = code.find("\n", i)
            i = n if end < 0 else end
            continue

        # Strings (and JS template literals, with ${ } inside them skipped)
        if ch in "\"'" or (kind == "js" and ch == "`"):
            quote = ch
            j = i + 1
            depth = 0
            while j < n:
                c = code[j]
                if c == "\\":
                    j += 2
                    continue
                if c == "\n":
                    line += 1
                    if quote != "`":
                        break  # a plain string cannot span lines; let the parser judge
                if quote == "`" and c == "$" and j + 1 < n and code[j + 1] == "{":
                    depth += 1
                    j += 2
                    continue
                if quote == "`" and c == "}" and depth:
                    depth -= 1
                elif c == quote and not depth:
                    break
                j += 1
            if j >= n:
                return f"file is cut off inside a string or template literal (started on line {line})", line
            i = j + 1
            continue

        # JS regex literal: a "/" where a value starts, e.g. after "(" "=" ","
        if kind == "js" and ch == "/" and _regex_can_start(code, i):
            j = i + 1
            in_class = False
            while j < n and code[j] != "\n":
                c = code[j]
                if c == "\\":
                    j += 2
                    continue
                if c == "[":
                    in_class = True
                elif c == "]":
                    in_class = False
                elif c == "/" and not in_class:
                    break
                j += 1
            if j < n and code[j] == "/":
                i = j + 1
                continue

        if ch in opening:
            stack.append((ch, line))
        elif ch in closing:
            if not stack or stack[-1][0] != pairs[ch]:
                # A mismatch can be a construct this small scanner does
                # not know; only node --check judges those.
                return None, None
            stack.pop()

        i += 1

    if stack:
        ch, opened = stack[-1]
        return (
            f"file is cut off: {len(stack)} bracket(s) never closed "
            f"(the '{ch}' from line {opened} is still open at the end)"
        ), line

    return None, None


def _node_check(path):
    node = shutil.which("node")
    if not node:
        return None
    try:
        out = subprocess.run(
            [node, "--check", str(path)],
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode == 0:
        return ""
    lines = [l for l in (out.stderr or out.stdout).splitlines() if l.strip()]
    # node prints "file:line", the code, a caret, then "SyntaxError: ..."
    where = lines[0].rsplit(":", 1)[-1] if lines else "?"
    message = next((l for l in lines if "Error" in l), lines[-1] if lines else "syntax error")
    return f"{message.strip()} on line {where}"


def check_file(path):
    """Returns an error message, or None when the file looks fine."""

    path = Path(path)
    suffix = path.suffix.lower()

    try:
        code = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return f"cannot read the file: {e}"

    if not code.strip():
        return "the file is empty"

    if suffix == ".json":
        try:
            json.loads(code)
        except json.JSONDecodeError as e:
            cut = e.pos >= len(code.rstrip()) - 1
            what = "file is cut off" if cut else "invalid JSON"
            return f"{what}: {e.msg} on line {e.lineno}"
        return None

    if suffix == ".css":
        problem, line = _scan_brackets(code, "css")
        return f"CSS {problem} on line {line}" if problem else None

    # JavaScript
    node = _node_check(path)
    if node == "":
        return None

    problem, line = _scan_brackets(code, "js")
    if problem:
        return f"JavaScript {problem} on line {line}"

    if node:
        return f"JavaScript {node}"

    return None


def is_truncated(error):
    text = (error or "").lower()
    return any(marker in text for marker in TRUNCATION_MARKERS)


def check_project(project_dir):
    """[{file, status, error}] for every JS / CSS / JSON file."""

    results = []
    for path in code_files(project_dir):
        error = check_file(path)
        results.append({
            "file": str(path),
            "status": "FAIL" if error else "PASS",
            "error": error,
        })
    return results
