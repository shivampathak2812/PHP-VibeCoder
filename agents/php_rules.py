"""
Code quality rules sent to Gemini whenever it writes PHP code
(project generation and refactoring). Changing this text also
invalidates the generation cache, so old answers are not reused.
"""

PHP_QUALITY_RULES = """
CODE QUALITY RULES (apply to every project):

Security
- Never put variables or user input inside SQL strings. Every query that
  uses a value must be a prepared statement with a placeholder
  (:name or ?) and the value passed to execute() / bind_param().
- If the project demonstrates queries, include at least one real query
  that takes user input (e.g. a filter or search form) as a bound
  parameter.
- Escape all output with htmlspecialchars($value, ENT_QUOTES, 'UTF-8').
- Use password_hash() / password_verify() for passwords and CSRF tokens
  for state-changing forms.
- Create the CSRF token once per session, never on every request:
  if (empty($_SESSION['csrf_token'])) { $_SESSION['csrf_token'] =
  bin2hex(random_bytes(32)); }  Overwriting it at the top of the page
  makes every form post fail with "Invalid CSRF token".
- Prepared statements are REAL (PDO emulation is off): a named
  placeholder may appear only ONCE in a query. For the same value in
  several places use different names (:q1, :q2, :q3), e.g.
  WHERE (:e1 <> '' AND email = :e2) with ':e1' => $email, ':e2' => $email. Bind LIMIT and
  OFFSET with PDO::PARAM_INT.
- Values read from the database can be NULL: use ($row['x'] ?? '')
  before passing them to string functions or htmlspecialchars().

Logins and sample users
- Never write a password hash by hand in SQL or code: it will not
  match any password. If the app has logins, include setup.php that
  creates the first admin with password_hash() (and refuses to run
  when an admin already exists), and/or a register page.
- In SETUP, state exactly how to log in (which page to open first and
  the username/password it creates).

Error handling
- Catch exceptions (PDOException, mysqli_sql_exception, ...), write the
  real message to error_log(), and show users only a generic message.
- Show detailed error messages only when an APP_DEBUG environment
  variable is true. Never echo $e->getMessage() to users otherwise.
- Never leave a page empty without explanation: when the database
  cannot be reached show "Could not connect to the database. Start
  MySQL (XAMPP Control Panel) and reload."; when a query returns no
  rows show a friendly "No ... yet" message instead of an empty list
  or an empty form.

Configuration
- Read database settings and APP_DEBUG from environment variables
  (getenv) with safe local defaults. No secrets in source code.

SQL scripts
- Schema scripts must be safe to run more than once:
  CREATE DATABASE / TABLE IF NOT EXISTS, UNIQUE keys on natural
  identifiers, and INSERT IGNORE (or ON DUPLICATE KEY UPDATE) for
  sample data so rows are never duplicated.

Code quality
- No duplicated logic: reuse a method instead of copying code.
- Comments must describe what the code really does.
- Use declare(strict_types=1) and type declarations.

Tutorial / "explain" requests
- When the user asks to learn or explain a concept, build a small
  working demo plus on-page explanations that cover: the recommended
  approach, common alternatives (e.g. PDO and mysqli for databases)
  with when to use each, and side-by-side UNSAFE vs SAFE examples.
"""