from pathlib import Path
import os
import re
import subprocess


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
        php -l (syntax) and, when the syntax is fine, a check that
        every __DIR__ require/include points to an existing file.
        """

        result = self._lint_file(file_path)

        if result["status"] != "PASS":
            return result

        root = Path(project_dir) if project_dir else Path(file_path).resolve().parent

        missing = find_missing_includes(file_path, root)

        if missing:
            errors = []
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
            "passed": passed,
            "failed": failed,
            "results": results
        }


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