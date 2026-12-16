"""
Runtime page check: starts PHP's built-in web server on the project,
opens every page once (GET) and reports what php -l cannot see:
fatal errors, warnings and notices printed on the page, HTTP 500, and
CSS / JS / image files the page links to that do not exist.

Set VIBECODER_PAGE_CHECK=0 to turn it off.
"""

import os
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urljoin, urlparse


SKIP_DIRS = {
    "includes", "include", "inc", "src", "config", "vendor", "lib", "libs",
    "partials", "templates", "classes", "models", "controllers", "app",
    "helpers", "views", "layouts", "components", "migrations", "tests",
}
SKIP_FILES = {
    "config.php", "db.php", "database.php", "connection.php", "functions.php",
    "helpers.php", "header.php", "footer.php", "navbar.php", "nav.php",
    "sidebar.php", "logout.php", "bootstrap.php", "init.php", "autoload.php",
}
PHP_ERROR = re.compile(
    r"(Fatal error|Parse error|Warning|Notice|Deprecated|Uncaught [A-Za-z\\]+)"
    r"\s*:?\s*(?P<message>.{0,300}?)\s+in\s+(?P<file>\S+\.php)\s+on\s+line\s+(?P<line>\d+)",
    re.S,
)
ASSET = re.compile(r"""<(?:link|script|img)\b[^>]*?\b(?:href|src)\s*=\s*["']([^"'#?]+)""", re.I)
MAX_PAGES = 40


def enabled():
    return os.getenv("VIBECODER_PAGE_CHECK", "1").lower() not in ("0", "false", "no", "off")


def pages(project_dir):
    """PHP files that are pages (opened in the browser), not includes."""

    root = Path(project_dir)
    found = []

    for path in sorted(root.rglob("*.php")):
        rel = path.relative_to(root)
        if any(part.lower() in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if path.name.lower() in SKIP_FILES or path.name.startswith("_"):
            continue
        found.append(rel)

    return found[:MAX_PAGES]


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _get(url, timeout=15):
    request = urllib.request.Request(url, headers={"User-Agent": "VibeCoder-PageCheck"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    try:
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", "replace"), response.geturl()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), url


def _owner(project_dir, reported_file, page):
    """Project file named in a PHP error message, else the page itself."""

    root = Path(project_dir).resolve()

    try:
        candidate = Path(reported_file).resolve()
        candidate.relative_to(root)
        return candidate
    except (ValueError, OSError):
        return root / page


def check_project(project_dir, php_executable="php"):
    """
    Returns {"checked": int, "problems": [{"file", "error"}]}.
    Returns checked = 0 when the server could not start.
    """

    project_dir = Path(project_dir).resolve()
    page_list = pages(project_dir)

    if not page_list:
        return {"checked": 0, "problems": []}

    port = _free_port()
    base = f"http://127.0.0.1:{port}/"

    try:
        server = subprocess.Popen(
            [php_executable, "-d", "display_errors=1", "-d", "error_reporting=E_ALL",
             "-d", "html_errors=0", "-S", f"127.0.0.1:{port}", "-t", str(project_dir)],
            cwd=str(project_dir), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except (FileNotFoundError, OSError):
        return {"checked": 0, "problems": []}

    problems = []
    checked_assets = {}

    try:
        for _ in range(50):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    break
            except OSError:
                time.sleep(0.1)

        for page in page_list:
            url = base + page.as_posix()

            try:
                status, body, final_url = _get(url)
            except Exception as e:
                problems.append({"file": str(project_dir / page),
                                 "error": f"Runtime error: opening {page.as_posix()} failed ({e})."})
                continue

            if status >= 500:
                problems.append({"file": str(project_dir / page),
                                 "error": f"Runtime error: {page.as_posix()} returned HTTP {status}. "
                                          f"{re.sub(r'<[^>]+>', ' ', body)[:300].strip()}"})

            for match in PHP_ERROR.finditer(body):
                owner = _owner(project_dir, match.group("file"), page)
                message = " ".join(match.group(0).split())
                problems.append({"file": str(owner),
                                 "error": f"Runtime error when opening {page.as_posix()}: {message}"})

            for asset in set(ASSET.findall(body)):
                if asset.startswith(("http:", "https:", "//", "data:", "mailto:", "javascript:")):
                    continue
                asset_url = urljoin(final_url, asset)
                if urlparse(asset_url).netloc != f"127.0.0.1:{port}":
                    continue
                if asset_url not in checked_assets:
                    try:
                        checked_assets[asset_url] = _get(asset_url, timeout=10)[0]
                    except Exception:
                        checked_assets[asset_url] = 0
                if checked_assets[asset_url] >= 400 or checked_assets[asset_url] == 0:
                    problems.append({"file": str(project_dir / page),
                                     "error": f"Missing file: {page.as_posix()} links to \"{asset}\" "
                                              f"but {urlparse(asset_url).path} does not exist. "
                                              "Fix the relative path or create the file."})
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()

    unique, seen = [], set()
    for problem in problems:
        key = (problem["file"], problem["error"])
        if key not in seen:
            seen.add(key)
            unique.append(problem)

    return {"checked": len(page_list), "problems": unique}
