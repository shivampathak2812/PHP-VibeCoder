"""
Project generation in background threads.

A Streamlit rerun stops whatever the script is doing. Opening another
chat, clicking a button or toggling anything is a rerun, so a project
generated inside the script was lost as soon as the user looked
elsewhere. Here each generation runs in its own thread, outside the
script. The page only reads the job's state (stage, files written so
far, live code) and can come and go freely; when the job ends it saves
the project to the history like before.

Jobs live in this module, which Python imports once per process, so
every session of the app sees the same jobs.
"""

import re
import threading
import time
import traceback
import uuid

# A finished job is kept this long so its page can still show the result.
KEEP_FINISHED_SECONDS = 3600

# Same format as the live preview in app.py: "FILE: path" + code block.
FILE_BLOCK_PATTERN = re.compile(
    r"^FILE:\s*(\S+)\s*\n(?:```[\w+-]*\n)?(.*?)(?=^FILE:|\Z)",
    re.MULTILINE | re.DOTALL
)

_jobs = {}
_lock = threading.Lock()


class Job:

    def __init__(self, owner, requirement, project_name, attachment, kind="generate"):
        self.id = uuid.uuid4().hex[:12]
        self.kind = kind                  # generate | edit (a change in a project chat)
        self.owner = owner
        self.requirement = requirement
        self.project_name = project_name
        self.attachment = attachment
        self.state = "running"            # running | done | error
        self.stage = "Planning the project"
        self.files = []                   # file names written so far
        self.current_file = None
        self.code_tail = ""
        self.started_at = time.time()
        self.finished_at = None
        self.result = None
        self.error = None
        self.project = None
        self.error_trace = None

    # ---------------- updates from the worker thread ----------------

    def on_progress(self, text):
        """Streaming text from the model."""

        blocks = FILE_BLOCK_PATTERN.findall(text)

        if blocks:
            self.files = [name.strip() for name, _ in blocks]
            self.current_file = self.files[-1]
            self.code_tail = blocks[-1][1].split("```")[0][-1500:]
            self.stage = f"Writing {self.current_file}"
        elif '"brand"' in text or text.lstrip().startswith("{"):
            # Product website kit: the model writes content as JSON.
            self.stage = "Writing the website content (products, specs, FAQ)"
        else:
            self.stage = (
                "Finding what to change" if self.kind == "edit"
                else "Planning the project"
            )

    def on_stage(self, text):
        self.stage = text

    # ---------------- read by the page ----------------

    @property
    def elapsed(self):
        end = self.finished_at or time.time()
        return int(end - self.started_at)

    @property
    def running(self):
        return self.state == "running"


def start(owner, requirement, project_name, attachment, run, on_done, on_error=None,
          kind="generate"):
    """
    Starts a job.

    run(job) does the work and returns the result dict; it should pass
    job.on_progress / job.on_stage to the generator.
    on_done(job) runs in the thread after success (for example to save
    the history); on_error(job) runs after a failure (job.error is set).
    """

    job = Job(owner, requirement, project_name, attachment, kind=kind)

    def worker():
        try:
            job.result = run(job)
            job.project = (job.result or {}).get("project", project_name)
            job.stage = "Saving the project"
            on_done(job)
            job.state = "done"
        except Exception as e:
            job.error = e
            job.error_trace = traceback.format_exc()
            job.state = "error"
            if on_error:
                try:
                    on_error(job)
                except Exception:
                    pass
        finally:
            job.finished_at = time.time()

    with _lock:
        _cleanup()
        _jobs[job.id] = job

    thread = threading.Thread(target=worker, name=f"vibe-job-{job.id}", daemon=True)
    thread.start()

    return job


def get(job_id):
    with _lock:
        return _jobs.get(job_id)


def for_owner(owner, running_only=False):
    """Newest first."""

    with _lock:
        jobs = [j for j in _jobs.values() if j.owner == owner]

    if running_only:
        jobs = [j for j in jobs if j.running]

    return sorted(jobs, key=lambda j: j.started_at, reverse=True)


def _cleanup():
    now = time.time()

    for job_id in [
        jid for jid, job in _jobs.items()
        if job.finished_at and now - job.finished_at > KEEP_FINISHED_SECONDS
    ]:
        del _jobs[job_id]
