from pathlib import Path

from agents.code_agent import PHPCodeAgent
from agents.php_tester import PHPTester, fix_include_paths, fix_sql_and_csrf
from agents.debug_agent import PHPDebugAgent, local_fix
from agents import file_checks
from agents import project_editor
from agents.project_writer import ProjectWriter


class PHPVibeCoder:

    def __init__(self, max_retries=3, api_key=None):
        self.code_agent = PHPCodeAgent(top_k=3, api_key=api_key)
        self.php_tester = PHPTester()
        self.debug_agent = PHPDebugAgent(api_key=api_key)
        self.max_retries = max_retries
        self.last_generation = None

    def generate_project(
        self,
        requirement,
        project_name="vibe-project",
        attachment_path=None,
        attachment_type=None,
        on_progress=None
    ):
        print("\n" + "=" * 70)
        print("STEP 1 - CODE GENERATION")
        print("=" * 70)

        print("\nGenerating PHP project...")

        if attachment_path:
            print(f"Attachment: {attachment_path}")
            print(f"Attachment type: {attachment_type}")

        result = self.code_agent.generate_code(
            requirement,
            project_name=project_name,
            attachment_path=attachment_path,
            attachment_type=attachment_type,
            on_progress=on_progress
        )

        self.last_generation = result

        project_dir = result["project_dir"]

        print("\nProject generated:")
        print(project_dir)

        print("\nFiles created:")
        for file_path in result["files_created"]:
            print(f"- {file_path}")

        return project_dir

    def test_project(self, project_dir):
        print("\n" + "=" * 70)
        print("PHP TESTING")
        print("=" * 70)

        report = self.php_tester.test_project(project_dir)

        print(f"\nPHP files: {report['total_files']}")
        print(f"Passed: {report['passed']}")
        print(f"Failed: {report['failed']}")

        for result in report["results"]:
            print(
                f"\n[{result['status']}] "
                f"{result['file']}"
            )

            if result["error"]:
                print(f"Error: {result['error']}")

        return report

    def debug_project(self, report):
        """
        Fix files that failed the PHP checks, cheapest step first:
        1. local fixes with no AI (BOM, leftover ``` fences, <?php tag,
           require/include paths that point to a missing file, a
           :placeholder used twice in one query, a CSRF token that is
           recreated on every request, links that start with "/")
        2. one AI request that returns only the changed lines (patch)
        3. one AI request that returns whole files (fallback)
        """

        failed_results = [
            result
            for result in report["results"]
            if result["status"] == "FAIL"
        ]

        if not failed_results:
            return

        print("\n" + "=" * 70)
        print("DEBUGGING ERRORS")
        print("=" * 70)

        allowed = {
            str(Path(result["file"]).resolve())
            for result in failed_results
        }

        # ---------------- 0. cut-off files ----------------
        # A file that stops in the middle (the model hit its output
        # limit) is finished by writing only its missing end.
        not_cut = []

        for result in failed_results:

            if not self._looks_cut_off(result):
                not_cut.append(result)
                continue

            print(f"Cut-off file, completing it: {result['file']}")

            try:
                completed = self.debug_agent.complete_file(
                    report["project_dir"], result["file"], result["error"]
                )
            except Exception as e:
                print(f"Completing failed: {e}")
                completed = None

            if completed:
                retest = self._retest(result["file"], report["project_dir"])
                if retest["status"] == "PASS":
                    print(f"Completed: {result['file']}")
                    continue
                result = retest

            not_cut.append(result)

        # Non-PHP files (JS / CSS / JSON) skip the PHP-only fixes and
        # the patch step: one whole-file request fixes them.
        other_files = [
            r for r in not_cut if Path(r["file"]).suffix.lower() != ".php"
        ]
        failed_results = [
            r for r in not_cut if Path(r["file"]).suffix.lower() == ".php"
        ]

        # ---------------- 1. local fixes ----------------
        remaining = []

        for result in failed_results:

            path = Path(result["file"])

            try:
                code = path.read_text(encoding="utf-8")
            except OSError:
                remaining.append(result)
                continue

            fixed = local_fix(code)

            if fixed != code:
                path.write_text(fixed, encoding="utf-8")

            paths_fixed = fix_include_paths(path, report["project_dir"])
            paths_fixed = fix_sql_and_csrf(path) or paths_fixed

            if fixed != code or paths_fixed:

                retest = self.php_tester.test_file(
                    path, report["project_dir"]
                )

                if retest["status"] == "PASS":
                    print(f"Fixed locally (no AI): {path}")
                    continue

                result = retest

            remaining.append(result)

        if not remaining and not other_files:
            return

        for result in remaining + other_files:
            print(f"- {result['file']}")

        # ---------------- 2. patch ----------------
        fixed_files = {}

        if remaining:
            try:

                fixed_files, remaining = self.debug_agent.debug_files_patch(
                    report["project_dir"],
                    remaining
                )

            except Exception as e:

                print(f"Patch debugging failed: {e}")

        remaining = remaining + other_files

        # ---------------- 3. whole files ----------------
        if remaining:

            print("\nSome files need a full rewrite...")

            fixed_files.update(
                self.debug_agent.debug_files(
                    report["project_dir"],
                    remaining
                )
            )

        for file_path, corrected_code in fixed_files.items():

            # Only overwrite files that were reported as broken.
            if file_path not in allowed:
                continue

            self.debug_agent.write_fixed_file(
                file_path,
                corrected_code
            )

            print(f"Fixed: {file_path}")

    @staticmethod
    def _looks_cut_off(result):
        """True for a file that ends in the middle of the code."""

        if not file_checks.is_truncated(result.get("error")):
            return False

        path = Path(result["file"])

        if path.suffix.lower() != ".php":
            return True

        # php -l says "unexpected end of file" also for one missing
        # brace; a cut-off file ends mid-statement instead.
        try:
            lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        except OSError:
            return False

        last = lines[-1].strip() if lines else ""

        return not last.endswith(("}", ";", "?>", ">", "*/"))

    def _retest(self, file_path, project_dir):
        path = Path(file_path)

        if path.suffix.lower() == ".php":
            return self.php_tester.test_file(path, project_dir)

        error = file_checks.check_file(path)

        return {
            "file": str(path),
            "status": "FAIL" if error else "PASS",
            "error": error,
        }

    def _remember(self, requirement, project_dir):
        """A tested project can be reused for similar requests later."""

        # A reused project is already in the memory.
        if self.last_generation and self.last_generation.get("source") == "reuse":
            return

        self.code_agent.remember_project(
            requirement, project_dir, self._model_used()
        )

    def _source(self):
        """"cache", "reuse", "adapt" or "generated"."""
        if self.last_generation:
            return self.last_generation.get("source")
        return None

    def _thinking_used(self):
        if self.last_generation:
            return self.last_generation.get("thinking")
        return None

    def _model_used(self):
        if self.last_generation:
            return self.last_generation.get("model")
        return None

    # ------------------------------------------------------------
    # Change an existing project (asked in its chat)
    # ------------------------------------------------------------

    def edit(
        self,
        project_dir,
        request,
        history=None,
        requirement=None,
        on_progress=None,
        on_stage=None
    ):
        """
        Applies a change asked in a project's chat: the model gets the
        whole project and the conversation and returns only the files
        it changes. Those are written into the project folder, then the
        project is tested and fixed like a new one.

        Returns {"changed": [...], "deleted": [...], "summary": text,
        "validated": bool, "test_report": ..., "model": ...}.
        """

        def stage(text):
            if on_stage:
                try:
                    on_stage(text)
                except Exception:
                    pass

        root = Path(project_dir).resolve()

        stage("Reading the project and the conversation")

        prompt = project_editor.build_edit_prompt(
            root, request, history=history, requirement=requirement
        )

        stage("Writing the changes")

        response, model = self.code_agent._ask_model(
            prompt, None, None, on_progress, None
        )

        writer = ProjectWriter(output_dir=root.parent)
        files = writer.extract_files(response)

        before = {p: p.stat().st_mtime for p in root.rglob("*") if p.is_file()}
        self.code_agent._apply_deletes(root, response)
        deleted = sorted(
            p.relative_to(root).as_posix() for p in before if not p.exists()
        )

        changed = []

        for file_data in files:

            if not file_data["content"].strip():
                continue

            relative = writer.validate_path(file_data["path"])
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(file_data["content"].rstrip() + "\n", encoding="utf-8")
            changed.append(relative.as_posix())

        summary = project_editor.summary_of(response)

        result = {
            "project_dir": str(root),
            "project": root.name,
            "changed": changed,
            "deleted": deleted,
            "summary": summary,
            "model": model,
            "validated": None,
            "test_report": None,
        }

        if not changed and not deleted:
            # Only an answer, nothing to change.
            return result

        report = None

        for attempt in range(1, self.max_retries + 1):

            stage(
                "Testing the project: PHP, JavaScript, CSS and every page"
                if attempt == 1
                else f"Re-testing after the fixes (round {attempt} of {self.max_retries})"
            )

            report = self.test_project(root)

            if not report.get("php_available", True) or report["failed"] == 0:
                break

            if attempt < self.max_retries:
                stage(
                    f"Found problems in {report['failed']} file(s). "
                    f"Fixing them (round {attempt} of {self.max_retries})"
                )
                try:
                    self.debug_project(report)
                except Exception as e:
                    print(f"Debugging after the edit failed: {e}")
                    break

        result["test_report"] = report
        result["validated"] = bool(
            report and report.get("php_available", True) and report["failed"] == 0
        )

        if result["validated"]:
            stage("All checks passed. Saving the project")

        return result

    def run(
        self,
        requirement,
        project_name="vibe-project",
        attachment_path=None,
        attachment_type=None,
        on_progress=None,
        on_stage=None
    ):
        """
        on_progress: optional callback(text_so_far) called while the
        project is being written (streaming).
        on_stage: optional callback(text) with a short description of
        the current step (writing, testing, fixing, ...), so a UI can
        show what is happening after the writing is done.
        """

        def stage(text):
            if on_stage:
                try:
                    on_stage(text)
                except Exception:
                    pass

        print("\n" + "=" * 70)
        print("PHP VIBECODER")
        print("=" * 70)

        print("\nUSER REQUIREMENT:")
        print(requirement)

        if attachment_path:
            print("\nUSER ATTACHMENT:")
            print(f"Path: {attachment_path}")
            print(f"Type: {attachment_type}")

        # --------------------------------------------------
        # STEP 1: Generate project
        # --------------------------------------------------

        stage("Writing the project")

        project_dir = self.generate_project(
            requirement=requirement,
            project_name=project_name,
            attachment_path=attachment_path,
            attachment_type=attachment_type,
            on_progress=on_progress
        )

        file_count = sum(1 for _ in Path(project_dir).rglob("*.php"))

        # --------------------------------------------------
        # STEP 2: Test project
        # --------------------------------------------------

        for attempt in range(1, self.max_retries + 1):

            print("\n" + "=" * 70)
            print(
                f"VALIDATION ATTEMPT "
                f"{attempt}/{self.max_retries}"
            )
            print("=" * 70)

            if attempt == 1:
                stage(
                    f"Testing {file_count} PHP files and the JS/CSS files: "
                    "syntax check, then opening every page"
                )
            else:
                stage(f"Re-testing after the fixes (round {attempt} of {self.max_retries})")

            report = self.test_project(project_dir)

            # --------------------------------------------------
            # PHP NOT INSTALLED: don't spend Gemini calls
            # "fixing" files that are not actually broken.
            # --------------------------------------------------

            if not report.get("php_available", True):

                self._remember(requirement, project_dir)

                print(
                    "\nPHP is not installed. "
                    "Skipping syntax validation."
                )

                return {
                    "success": True,
                    "validated": False,
                    "project_dir": project_dir,
                    "project": Path(project_dir).name,
                    "attempts": 0,
                    "test_report": report,
                    "model": self._model_used(),
                    "thinking": self._thinking_used(),
                    "source": self._source()
                }

            # --------------------------------------------------
            # SUCCESS
            # --------------------------------------------------

            if report["failed"] == 0:

                stage("All checks passed. Saving the project")

                self._remember(requirement, project_dir)

                print("\n" + "=" * 70)
                print("PROJECT VALIDATION SUCCESSFUL")
                print("=" * 70)

                print(
                    f"\nAll {report['passed']} PHP files "
                    "passed syntax validation."
                )

                return {
                    "success": True,
                    "validated": True,
                    "model": self._model_used(),
                    "thinking": self._thinking_used(),
                    "source": self._source(),
                    "project_dir": project_dir,
                    "project": Path(project_dir).name,
                    "attempts": attempt,
                    "test_report": report
                }

            # --------------------------------------------------
            # FAILURE
            # --------------------------------------------------

            if attempt < self.max_retries:

                print("\nPHP errors detected.")

                stage(
                    f"Found problems in {report['failed']} file(s). "
                    f"Fixing them (round {attempt} of {self.max_retries})"
                )

                try:

                    self.debug_project(report)

                except Exception as e:

                    # The project itself was generated; keep it and
                    # report the debugging failure instead of losing it.
                    return {
                        "success": False,
                        "model": self._model_used(),
                    "thinking": self._thinking_used(),
                    "source": self._source(),
                        "project_dir": project_dir,
                        "project": Path(project_dir).name,
                        "attempts": attempt,
                        "test_report": report,
                        "error": f"Automatic debugging failed: {e}"
                    }

                print("\nRe-testing fixed project...")

            else:

                print("\n" + "=" * 70)
                print("PROJECT VALIDATION FAILED")
                print("=" * 70)

                print(
                    f"\nMaximum retries reached: "
                    f"{self.max_retries}"
                )

                return {
                    "success": False,
                    "model": self._model_used(),
                    "thinking": self._thinking_used(),
                    "source": self._source(),
                    "project_dir": project_dir,
                    "project": Path(project_dir).name,
                    "attempts": attempt,
                    "test_report": report
                }


if __name__ == "__main__":
    print("PHPVibeCoder module loaded successfully.")
    print("Use PHPVibeCoder.run() with a dynamic requirement.")