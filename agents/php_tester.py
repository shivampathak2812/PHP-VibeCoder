from pathlib import Path
import os
import re
import subprocess

from agents import file_checks
from agents import page_checker


# require / include whose path is built from the file's own folder:
#   require_once __DIR__ . '/../src/Database.php';
#   require dirname(__DIR__) . '/config/app.php';
#   include dirname(__DIR__, 2) . "/lib/x.php";
INCLUDE_PATTERN = re.compile(
    r"\b(?P<kind>require_once|require|include_once|include)\b\s*\(?\s*"
    r"(?P<base>__DIR__|dirname\(\s*__DIR__\s*(?:,\s*(?P<levels>\d+)\s*)?\))"
    r"\s*\.\s*(?P<quote>['\"])(?P<path>[^'\"$]+)(?P=quote)"
)


def _base_dir(file_path, match):
    """Folder that __DIR__ / dirname(__DIR__, n) points to."""

    base = Path(file_path).resolve().parent

    if match.group("base").startswith("dirname"):
        for _ in range(int(match.group("levels") or 1)):
            base = base.parent

    return base


def find_missing_includes(file_path, project_dir):
    """
    Includes built from __DIR__ that point to a file that does not
    exist (php -l does not notice them; PHP stops with a fatal error
    when the page is opened). Returns [{line, statement, target}].
    """

    project_dir = Path(project_dir).resolve()

    try:
        code = Path(file_path).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []

    missing = []

    for match in INCLUDE_PATTERN.finditer(code):

        target = Path(
            os.path.normpath(_base_dir(file_path, match) / match.group("path").lstrip("/\\"))
        )

        if target.is_file():
            continue

        # Composer's vendor/ folder is created later by
        # "composer install"; it is not part of the generated files.
        if "vendor" in target.relative_to(target.anchor).parts:
            continue

        missing.append({
            "line": code.count("\n", 0, match.start()) + 1,
            "statement": match.group(0),
            "target": target,
            "outside": project_dir not in target.parents,
        })

    return missing


def fix_include_paths(file_path, project_dir):
    """
    Repairs __DIR__ includes that point to a missing file when exactly
    one file with that name exists in the project: the path is
    rewritten relative to the including file. No AI needed.
    Returns True if the file was changed.
    """

    project_dir = Path(project_dir).resolve()
    file_path = Path(file_path).resolve()

    try:
        code = file_path.read_text(encoding="utf-8")
    except OSError:
        return False

    def replace(match):

        target = Path(
            os.path.normpath(_base_dir(file_path, match) / match.group("path").lstrip("/\\"))
        )

        if target.is_file():
            return match.group(0)

        candidates = [
            found for found in project_dir.rglob(target.name)
            if found.is_file()
        ]

        if len(candidates) != 1:
            return match.group(0)

        relative = os.path.relpath(candidates[0], file_path.parent)
        relative = "/" + relative.replace(os.sep, "/")
        quote = match.group("quote")

        return (
            f"{match.group('kind')} __DIR__ . {quote}{relative}{quote}"
        )

    fixed = INCLUDE_PATTERN.sub(replace, code)

    if fixed == code:
        return False

    file_path.write_text(fixed, encoding="utf-8")
    return True


# PHP string literals ('...' or "...") that hold an SQL statement.
STRING_PATTERN = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"", re.S)
SQL_WORDS = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|REPLACE)\b", re.I)
# :name placeholders (not ::static calls, not times like 10:30)
PLACEHOLDER = re.compile(r"(?<![:\w]):([A-Za-z_]\w*)")

# CSRF token written at the top level of a page without a check, so a
# new token replaces the old one on every request and every form post
# fails with "Invalid CSRF token".
CSRF_RESET = re.compile(
    r"^(?P<stmt>\$_SESSION\[(?P<q>['\"])(?P<key>csrf\w*)(?P=q)\]\s*=\s*[^;\n]+;)",
    re.M | re.I,
)


def _line(code, pos):
    return code.count("\n", 0, pos) + 1


def find_repeated_placeholders(code):
    """
    SQL strings that use the same :name placeholder more than once.
    PDO with real prepared statements (emulation off) stops with
    "SQLSTATE[HY093]: Invalid parameter number" when the query runs;
    php -l does not notice. Returns [{line, names}].
    """

    problems = []

    for match in STRING_PATTERN.finditer(code):
        text = match.group(0)[1:-1]

        if not SQL_WORDS.search(text):
            continue

        names = PLACEHOLDER.findall(text)
        repeated = sorted({name for name in names if names.count(name) > 1})

        if repeated:
            problems.append({"line": _line(code, match.start()), "names": repeated})

    return problems


def find_csrf_resets(code):
    """Top-level lines that overwrite the CSRF token on every request."""

    return [
        {"line": _line(code, match.start()), "statement": match.group("stmt")}
        for match in CSRF_RESET.finditer(code)
    ]


def fix_csrf_resets(code):
    """Create the CSRF token only when the session has none yet."""

    def replace(match):
        q, key = match.group("q"), match.group("key")
        return f"if (empty($_SESSION[{q}{key}{q}])) {{ {match.group('stmt')} }}"

    return CSRF_RESET.sub(replace, code)


def fix_repeated_placeholders(code):
    """
    Renames a repeated placeholder (:e used twice -> :e1, :e2) and adds
    the matching keys to the execute() array, when the file binds that
    name in exactly one place (':e' => $email). Anything less clear is
    left for the AI debug step.
    """

    for problem in find_repeated_placeholders(code):
        for name in problem["names"]:

            key = re.compile(
                r"(?P<q>['\"]):?" + re.escape(name) + r"(?P=q)\s*=>\s*(?P<value>[^,\n\]]+?)\s*(?P<end>,|(?=\s*\]))"
            )
            keys = list(key.finditer(code))

            strings = [
                m for m in STRING_PATTERN.finditer(code)
                if SQL_WORDS.search(m.group(0))
                and PLACEHOLDER.findall(m.group(0)).count(name) > 1
            ]

            if len(keys) != 1 or len(strings) != 1:
                continue

            sql = strings[0]
            count = [0]

            def number(m):
                if m.group(1) != name:
                    return m.group(0)
                count[0] += 1
                return f":{name}{count[0]}"

            new_sql = PLACEHOLDER.sub(number, sql.group(0))
            value = keys[0].group("value")
            q = keys[0].group("q")
            new_keys = ", ".join(
                f"{q}:{name}{i}{q} => {value}" for i in range(1, count[0] + 1)
            ) + keys[0].group("end")

            # Replace the later match first so positions stay valid
            edits = sorted(
                [(sql.start(), sql.end(), new_sql),
                 (keys[0].start(), keys[0].end(), new_keys)],
                reverse=True,
            )
            for start, end, text in edits:
                code = code[:start] + text + code[end:]

    return code


# href="/css/style.css", src="/js/app.js", action="/contact.php": the
# leading "/" points to http://localhost/, but on XAMPP the project
# runs in a sub-folder, so the file is not found (page without CSS,
# broken links). "//cdn..." and full URLs are fine.
ROOT_PATH = re.compile(r"""(?P<attr>\b(?:href|src|action))\s*=\s*(?P<q>["'])/(?![/])(?P<rest>[^"'<>]*)(?P=q)""", re.I)


def find_root_paths(code):
    return [
        {"line": _line(code, m.start()), "text": m.group(0)}
        for m in ROOT_PATH.finditer(code)
    ]


def fix_root_paths(code):
    """href="/css/x.css" -> href="css/x.css" (relative to the page)."""

    def replace(m):
        rest = m.group("rest")
        q = m.group("q")
        return f"{m.group('attr')}={q}{rest if rest else 'index.php'}{q}"

    return ROOT_PATH.sub(replace, code)


def fix_sql_and_csrf(file_path):
    """Applies the two local fixes above. Returns True if changed."""

    path = Path(file_path)

    try:
        code = path.read_text(encoding="utf-8")
    except OSError:
        return False

    fixed = fix_root_paths(fix_csrf_resets(fix_repeated_placeholders(code)))

    if fixed == code:
        return False

    path.write_text(fixed, encoding="utf-8")
    return True


class PHPTester:
    def __init__(self, php_executable="php"):
        self.php_executable = php_executable

    def find_php_files(self, project_dir):
        project_dir = Path(project_dir)

        return sorted(
            file for file in project_dir.rglob("*.php")
            if file.is_file()
        )

    def test_file(self, file_path, project_dir=None):
        """
        php -l (syntax) and, when the syntax is fine, checks that php -l
        cannot see: every __DIR__ require/include points to an existing
        file, no SQL string repeats a :placeholder, the CSRF token is
        not recreated on every request, and no link starts with "/".
        """

        result = self._lint_file(file_path)

        if result["status"] != "PASS":
            return result

        root = Path(project_dir) if project_dir else Path(file_path).resolve().parent

        missing = find_missing_includes(file_path, root)

        errors = []

        if missing:
            for item in missing:
                where = (
                    "outside the project folder"
                    if item["outside"]
                    else "missing"
                )
                errors.append(
                    f"PHP Fatal error: {item['statement']} fails: "
                    f"{item['target']} is {where}. __DIR__ is the folder "
                    f"of this file; fix the relative path. "
                    f"on line {item['line']}"
                )

        try:
            code = Path(file_path).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            code = ""

        for item in find_repeated_placeholders(code):
            names = ", ".join(f":{name}" for name in item["names"])
            errors.append(
                f"PHP Fatal error: SQLSTATE[HY093]: Invalid parameter number. "
                f"The query uses {names} more than once; with real prepared "
                f"statements each placeholder may appear only once. Use "
                f"different names (e.g. :{item['names'][0]}1, "
                f":{item['names'][0]}2) and bind each in execute(). "
                f"on line {item['line']}"
            )

        for item in find_csrf_resets(code):
            errors.append(
                f"Logic error: {item['statement']} creates a new CSRF token on "
                f"every request, so every form post fails with an invalid "
                f"token. Create it only when empty: if (empty($_SESSION[...])) "
                f"{{ ... }}. on line {item['line']}"
            )

        for item in find_root_paths(code):
            errors.append(
                f"Broken link: {item['text']} starts with \"/\", which points "
                f"to http://localhost/ instead of the project folder on XAMPP. "
                f"Use a relative path (no leading slash). on line {item['line']}"
            )

        if errors:
            return {
                "file": str(file_path),
                "status": "FAIL",
                "error": "\n".join(errors)
            }

        return result

    def _lint_file(self, file_path):
        try:
            result = subprocess.run(
                [
                    self.php_executable,
                    "-l",
                    str(file_path)
                ],
                capture_output=True,
                text=True
            )

            if result.returncode == 0:
                return {
                    "file": str(file_path),
                    "status": "PASS",
                    "error": None
                }

            return {
                "file": str(file_path),
                "status": "FAIL",
                "error": (
                    result.stderr.strip()
                    or result.stdout.strip()
                )
            }

        except FileNotFoundError:
            return {
                "file": str(file_path),
                "status": "FAIL",
                "error": "PHP executable was not found."
            }

        except Exception as e:
            return {
                "file": str(file_path),
                "status": "FAIL",
                "error": str(e)
            }

    def test_project(self, project_dir):
        php_files = self.find_php_files(project_dir)

        results = []

        for file_path in php_files:
            result = self.test_file(file_path, project_dir)
            results.append(result)

        pages_checked = self._check_pages(project_dir, results)

        # JavaScript, CSS and JSON files (php -l does not see them; a
        # cut-off .js file broke whole projects while PHP passed).
        asset_results = file_checks.check_project(project_dir)
        results.extend(asset_results)

        passed = sum(
            1 for result in results
            if result["status"] == "PASS"
        )

        failed = sum(
            1 for result in results
            if result["status"] == "FAIL"
        )

        php_available = not any(
            result["error"] == "PHP executable was not found."
            for result in results
        )

        return {
            "project_dir": str(project_dir),
            "php_available": php_available,
            "total_files": len(php_files),
            "asset_files": len(asset_results),
            "pages_checked": pages_checked,
            "passed": passed,
            "failed": failed,
            "results": results
        }


    def _check_pages(self, project_dir, results):
        """
        When every file passes php -l, open each page on PHP's built-in
        server (agents/page_checker.py) and turn runtime errors and
        missing CSS/JS files into FAIL results for the debug step.
        Returns the number of pages opened.
        """

        if not page_checker.enabled() or not results:
            return 0

        if any(r["status"] != "PASS" for r in results):
            return 0

        check = page_checker.check_project(project_dir, self.php_executable)
        by_file = {str(Path(r["file"]).resolve()): r for r in results}

        for problem in check["problems"]:
            key = str(Path(problem["file"]).resolve())
            result = by_file.get(key)

            if result is None:
                result = {"file": problem["file"], "status": "PASS", "error": None}
                results.append(result)
                by_file[key] = result

            result["status"] = "FAIL"
            result["error"] = (
                (result["error"] + "\n") if result["error"] else ""
            ) + problem["error"]

        return check["checked"]


def main():
    project_dir = str(
        Path(__file__).resolve().parent.parent
        / "generated_projects" / "php-project"
    )

    print("=" * 70)
    print("PHP VibeCoder - PHP Testing Agent")
    print("=" * 70)

    tester = PHPTester()

    report = tester.test_project(project_dir)

    print(f"\nProject: {report['project_dir']}")
    print(f"PHP files: {report['total_files']}")
    print(f"Passed: {report['passed']}")
    print(f"Failed: {report['failed']}")

    print("\n" + "-" * 70)
    print("TEST RESULTS")
    print("-" * 70)

    for result in report["results"]:
        print(f"\n[{result['status']}] {result['file']}")

        if result["error"]:
            print(f"Error: {result['error']}")

    print("\n" + "=" * 70)

    if report["failed"] == 0:
        print("ALL PHP FILES PASSED")
    else:
        print("PHP PROJECT HAS ERRORS")

    print("=" * 70)


if __name__ == "__main__":
    main()