#!/usr/bin/env python3
"""Structure and configuration checks for recipe-box-api.

  The entry points hold only startup code, and the code did not just move
   into the package root:
    - app.py / wsgi.py contain only: import create_app, app = create_app(),
         and an optional `if __name__ == "__main__": app.run()`
    - the app an entry point builds is identical to a fresh create_app()
         (same routes, hooks, error handlers and config), so it adds nothing
    - app/__init__.py holds imports and create_app only
    - app/__init__.py has no unused imports
    - only config.py reads the environment or .env
    - no module imports helpers from the package root (`from app import X`)
    - no entry point names a config
    -the production entry point runs with DEBUG and TESTING off

  Configuration settings take effect:
    - each config name gives the expected DEBUG / TESTING / DATABASE_URL
    - a DATABASE_URL set only in .env reaches app.config
    - a JWT_SECRET set only in .env reaches app.config
    - importing the package works with no settings; create_app() then
        fails with a clear RuntimeError naming JWT_SECRET
    - an unknown config name raises instead of silently falling back
    - .env.example shows DATABASE_URL as a plain file path

Nothing in the repo is touched: the target version is extracted with
`git archive` (or copied, if you pass a directory) into a temp folder, and
each runtime check runs in its own fresh copy and Python process, with
JWT_SECRET, DATABASE_URL and config-selection variables removed from the
environment so your shell and .env cannot affect the result.

Run it with the project's virtualenv Python:

    venv/bin/python check_structure.py                  # checks HEAD
    venv/bin/python check_structure.py --target .       # uncommitted work

Exit code: 0 = all checks pass, 1 = a check failed, 2 = harness error.
"""

import argparse
import ast
import fnmatch
import io
import json
import os
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile

PACKAGE = "app"
FACTORY_MODULE = "app/__init__.py"
CONFIG_MODULE = "config.py"
TEST_SECRET = "structure-check-secret-not-a-real-key-0123456789"
DOTENV_SECRET = "dotenv-only-secret-not-a-real-key-9876543210"
SETTING_VARS = ["JWT_SECRET", "DATABASE_URL"]
SELECTOR_VARS = ["APP_ENV", "FLASK_ENV", "FLASK_DEBUG", "FLASK_CONFIG",
                 "FLASK_APP"]
DEFAULT_EXCLUDE = ["tests/*", "test_*.py", "*_test.py",
                   "compare_refactor.py", "check_structure.py"]
SKIP_DIRS = {".git", ".claude", "venv", ".venv", "__pycache__",
             "node_modules"}
COPY_IGNORE = shutil.ignore_patterns(*SKIP_DIRS, "*.db", ".env")


# --------------------------------------------------------------------------
# Shared AST helpers
# --------------------------------------------------------------------------

def parse(path):
    with open(path, encoding="utf-8") as f:
        return ast.parse(f.read(), filename=path)


def snippet(node):
    text = ast.unparse(node).splitlines()[0]
    return text if len(text) <= 72 else text[:69] + "..."


def is_docstring(index, node):
    return (index == 0 and isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str))


def is_literal(node):
    try:
        ast.literal_eval(node)
        return True
    except Exception:
        return False


def is_main_guard(node):
    t = node.test
    return (isinstance(t, ast.Compare) and isinstance(t.left, ast.Name)
            and t.left.id == "__name__" and len(t.comparators) == 1
            and isinstance(t.comparators[0], ast.Constant)
            and t.comparators[0].value == "__main__")


def factory_call(tree):
    """Return the `x = create_app(...)` Assign node at module level, if any."""
    for node in tree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name)
                and node.value.func.id == "create_app"):
            return node
    return None


# --------------------------------------------------------------------------
# Runtime checks: each runs in its own process inside a fresh copy.
# --------------------------------------------------------------------------

def find_flask_app(namespace):
    from flask import Flask
    for value in namespace.values():
        if isinstance(value, Flask):
            return value
    return None


def fingerprint(app):
    errors = []
    for scope, by_code in app.error_handler_spec.items():
        for code, handlers in by_code.items():
            for exc in handlers:
                errors.append(f"{scope}:{code}:{exc.__name__}")
    return {
        "routes": sorted(
            f"{','.join(sorted(r.methods - {'HEAD', 'OPTIONS'}))} "
            f"{r.rule} -> {r.endpoint}"
            for r in app.url_map.iter_rules()),
        "blueprints": sorted(app.blueprints),
        "before_request": {str(k): len(v)
                           for k, v in app.before_request_funcs.items()},
        "after_request": {str(k): len(v)
                          for k, v in app.after_request_funcs.items()},
        "teardown_request": {str(k): len(v)
                             for k, v in app.teardown_request_funcs.items()},
        "teardown_appcontext": len(app.teardown_appcontext_funcs),
        "error_handlers": sorted(errors),
        # Values are compared but never printed (they may hold secrets).
        "config": {k: repr(v) for k, v in app.config.items()},
    }


def rt_b2_entry_adds_nothing(params):
    from app import create_app
    details, ok = [], True
    for entry in params["entries"]:
        if not os.path.exists(entry):
            continue
        call = factory_call(parse(entry))
        if call is None:
            details.append(f"{entry}: no `app = create_app(...)` to compare")
            ok = False
            continue
        try:
            call_expr = call.value
            if not isinstance(call_expr, ast.Call):
                raise TypeError("create_app() was not a call expression")
            args = [ast.literal_eval(a) for a in call_expr.args]
            kwargs = {k.arg: ast.literal_eval(k.value)
                      for k in call_expr.keywords if k.arg is not None}
        except Exception:
            details.append(f"{entry}: create_app() arguments are computed, "
                           "so they cannot be reproduced")
            ok = False
            continue
        entry_app = find_flask_app(runpy.run_path(entry, run_name="entry_check"))
        if entry_app is None:
            details.append(f"{entry}: no Flask app found after running it")
            ok = False
            continue
        a, b = fingerprint(entry_app), fingerprint(create_app(*args, **kwargs))
        diffs = []
        for key in a:
            if a[key] == b[key]:
                continue
            if key == "config":
                changed = sorted(k for k in set(a[key]) | set(b[key])
                                 if a[key].get(k) != b[key].get(k))
                diffs.append(f"config keys differ: {', '.join(changed)}")
            elif isinstance(a[key], list):
                extra = sorted(set(a[key]) - set(b[key]))
                missing = sorted(set(b[key]) - set(a[key]))
                if extra:
                    diffs.append(f"{key} only in entry app: {extra}")
                if missing:
                    diffs.append(f"{key} missing from entry app: {missing}")
            else:
                diffs.append(f"{key}: entry {a[key]} vs factory {b[key]}")
        if diffs:
            ok = False
            details += [f"{entry}: {d}" for d in diffs]
        else:
            details.append(f"{entry}: identical to create_app"
                           f"({', '.join(map(repr, args))})")
    return {"B2": {"ok": ok, "detail": details}}


def rt_b4b_production_entry(params):
    entry = params["prod_entry"]
    if not os.path.exists(entry):
        return {"B4b": {"ok": False, "detail": [f"{entry} not found"]}}
    app = find_flask_app(runpy.run_path(entry, run_name="entry_check"))
    if app is None:
        return {"B4b": {"ok": False,
                        "detail": [f"{entry}: no Flask app found"]}}
    ok = not app.debug and not app.testing
    return {"B4b": {"ok": ok, "detail": [
        f"{entry} with no config variable set: DEBUG={app.debug}, "
        f"TESTING={bool(app.testing)}"]}}


def rt_c1_config_matrix(params):
    from app import create_app
    seen, details, ok = {}, [], True
    for name in params["configs"]:
        try:
            cfg = create_app(name).config
            seen[name] = {"DEBUG": bool(cfg.get("DEBUG")),
                          "TESTING": bool(cfg.get("TESTING")),
                          "DATABASE_URL": cfg.get("DATABASE_URL")}
            details.append(f"{name}: DEBUG={seen[name]['DEBUG']}, "
                           f"TESTING={seen[name]['TESTING']}, "
                           f"DATABASE_URL={seen[name]['DATABASE_URL']!r}")
        except Exception as exc:
            ok = False
            details.append(f"{name}: create_app raised "
                           f"{type(exc).__name__}: {exc}")
    expectations = {
        "development": lambda c: c["DEBUG"],
        "production": lambda c: not c["DEBUG"] and not c["TESTING"],
        "testing": lambda c: c["TESTING"] and all(
            c["DATABASE_URL"] != other["DATABASE_URL"]
            for n, other in seen.items() if n != "testing"),
    }
    for name, cfg in seen.items():
        if not cfg["DATABASE_URL"]:
            ok = False
            details.append(f"{name}: DATABASE_URL is empty")
        rule = expectations.get(name)
        if rule and not rule(cfg):
            ok = False
            details.append(f"{name}: not as expected (development needs "
                           "DEBUG on; production needs DEBUG and TESTING "
                           "off; testing needs TESTING on and its own "
                           "database)")
    return {"C1": {"ok": ok, "detail": details}}


def rt_c2_c3_dotenv_only(params):
    from app import create_app
    cfg = create_app("development").config
    want_db = params["dotenv_db"]
    got_db = cfg.get("DATABASE_URL")
    got_db_abs = os.path.abspath(got_db) if got_db else None
    c2 = {"ok": got_db_abs == want_db,
          "detail": [f".env sets {want_db!r}; app.config has {got_db!r}"]}
    if "JWT_SECRET" not in cfg:
        c3 = {"ok": False, "detail": ["app.config has no JWT_SECRET key"]}
    elif cfg["JWT_SECRET"] == DOTENV_SECRET:
        c3 = {"ok": True, "detail": ["app.config JWT_SECRET matches .env"]}
    else:
        c3 = {"ok": False,
              "detail": ["app.config JWT_SECRET does not match .env"]}
    return {"C2": c2, "C3": c3}


def rt_c4_missing_settings(params):
    try:
        import app as package
    except Exception as exc:
        return {"C4": {"ok": False, "detail": [
            f"importing the package raises {type(exc).__name__}: {exc}"]}}
    try:
        package.create_app("production")
    except RuntimeError as exc:
        ok = "JWT_SECRET" in str(exc)
        note = "" if ok else " (message does not name JWT_SECRET)"
        return {"C4": {"ok": ok, "detail": [
            f"import works; create_app raises RuntimeError: {exc}{note}"]}}
    except Exception as exc:
        return {"C4": {"ok": False, "detail": [
            f"create_app raises {type(exc).__name__} instead of "
            f"RuntimeError: {exc}"]}}
    return {"C4": {"ok": False, "detail": [
        "create_app('production') built an app with no JWT_SECRET set"]}}


def rt_c5_unknown_config(params):
    from app import create_app
    try:
        create_app("no-such-config")
    except Exception as exc:
        return {"C5": {"ok": True, "detail": [
            f"raises {type(exc).__name__}: {exc}"]}}
    return {"C5": {"ok": False, "detail": [
        "create_app('no-such-config') returned an app (it silently falls "
        "back to a default config)"]}}


RUNTIME_CHECKS = {
    "b2": rt_b2_entry_adds_nothing,
    "b4b": rt_b4b_production_entry,
    "c1": rt_c1_config_matrix,
    "c2c3": rt_c2_c3_dotenv_only,
    "c4": rt_c4_missing_settings,
    "c5": rt_c5_unknown_config,
}


def worker(check, src, out, params_json):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path[:] = [src] + [
        p for p in sys.path if os.path.abspath(p or ".") != script_dir
    ]
    params = json.loads(params_json)
    try:
        result = RUNTIME_CHECKS[check](params)
    except Exception as exc:
        result = {"_error": f"{type(exc).__name__}: {exc}"}
    with open(out, "w") as f:
        json.dump(result, f)


# --------------------------------------------------------------------------
# Static checks
# --------------------------------------------------------------------------

def python_files(root, exclude):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if not name.endswith(".py"):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), root)
            rel = rel.replace(os.sep, "/")
            if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(name, pat)
                   for pat in exclude):
                continue
            found.append(rel)
    return sorted(found)


def check_entries_static(root, entries):
    b1, b4a, present = [], [], []
    for entry in entries:
        path = os.path.join(root, entry)
        if not os.path.exists(path):
            continue
        present.append(entry)
        tree = parse(path)
        app_names = set()
        for i, node in enumerate(tree.body):
            loc = f"{entry}:{node.lineno}"
            if is_docstring(i, node):
                continue
            if (isinstance(node, ast.ImportFrom) and node.level == 0
                    and node.module == PACKAGE):
                extra = [a.name for a in node.names if a.name != "create_app"]
                if extra:
                    b1.append(f"{loc}  imports more than create_app: "
                              f"{', '.join(extra)}")
                continue
            if isinstance(node, ast.Assign) and node is factory_call(tree):
                call = node.value
                if not isinstance(call, ast.Call):
                    continue
                if not all(is_literal(a) for a in call.args) or not all(
                        is_literal(k.value) for k in call.keywords):
                    b1.append(f"{loc}  computes create_app() arguments: "
                              f"{snippet(node)}")
                if call.args or call.keywords:
                    b4a.append(f"{loc}  names a config: {snippet(node)}")
                if isinstance(node.targets[0], ast.Name):
                    app_names.add(node.targets[0].id)
                continue
            if isinstance(node, ast.If) and is_main_guard(node) \
                    and not node.orelse:
                for stmt in node.body:
                    call = stmt.value if isinstance(stmt, ast.Expr) else None
                    plain_run = (
                        isinstance(call, ast.Call)
                        and isinstance(call.func, ast.Attribute)
                        and call.func.attr == "run"
                        and isinstance(call.func.value, ast.Name)
                        and call.func.value.id in app_names
                        and not call.args
                        and all(k.arg in ("host", "port")
                                for k in call.keywords))
                    if not plain_run:
                        b1.append(f"{entry}:{stmt.lineno}  more than "
                                  f"app.run(): {snippet(stmt)}")
                continue
            b1.append(f"{loc}  {snippet(node)}")
    return present, b1, b4a


def check_factory_static(root):
    path = os.path.join(root, FACTORY_MODULE)
    if not os.path.exists(path):
        missing = [f"{FACTORY_MODULE} not found"]
        return missing, missing
    tree = parse(path)
    top, has_factory = [], False
    for i, node in enumerate(tree.body):
        if is_docstring(i, node) or isinstance(node, (ast.Import,
                                                      ast.ImportFrom)):
            continue
        if isinstance(node, ast.FunctionDef) and node.name == "create_app":
            has_factory = True
            continue
        top.append(f"{FACTORY_MODULE}:{node.lineno}  {snippet(node)}")
    if not has_factory:
        top.insert(0, f"{FACTORY_MODULE}: no create_app function")

    bound = {}
    for node in tree.body:
        if isinstance(node, ast.Import):
            for a in node.names:
                bound[a.asname or a.name.split(".")[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                if a.name != "*":
                    bound[a.asname or a.name] = node.lineno
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    unused = [f"{FACTORY_MODULE}:{line}  {name}"
              for name, line in sorted(bound.items(), key=lambda x: x[1])
              if name not in used]
    return top, unused


def check_env_reads(root, files):
    hits = set()
    for rel in files:
        if rel == CONFIG_MODULE:
            continue
        tree = parse(os.path.join(root, rel))
        for node in ast.walk(tree):
            line = getattr(node, "lineno", None)
            if (isinstance(node, ast.Attribute)
                    and node.attr in ("environ", "getenv")
                    and isinstance(node.value, ast.Name)
                    and node.value.id == "os"):
                hits.add((rel, line, f"os.{node.attr}"))
            elif (isinstance(node, ast.Name)
                  and node.id in ("load_dotenv", "dotenv_values", "getenv",
                                  "environ")
                  and isinstance(node.ctx, ast.Load)):
                hits.add((rel, line, node.id))
            elif isinstance(node, ast.ImportFrom) and node.module == "dotenv":
                hits.add((rel, line, "imports dotenv"))
    return [f"{rel}:{line}  {what}" for rel, line, what in sorted(hits)]


def check_root_imports(root, files, entries):
    pkg_dir = os.path.join(root, PACKAGE)
    submodules = set()
    if os.path.isdir(pkg_dir):
        for name in os.listdir(pkg_dir):
            if name.endswith(".py") and name != "__init__.py":
                submodules.add(name[:-3])
            elif (os.path.isdir(os.path.join(pkg_dir, name))
                  and name not in SKIP_DIRS):
                submodules.add(name)

    def target(rel, node):
        if node.level == 0:
            return node.module
        parts = [p for p in os.path.dirname(rel).split("/") if p]
        if node.level - 1 > len(parts):
            return None
        base = parts[: len(parts) - (node.level - 1)]
        if node.module:
            base += node.module.split(".")
        return ".".join(base)

    problems = []
    for rel in files:
        if rel in entries or rel == FACTORY_MODULE:
            continue
        for node in ast.walk(parse(os.path.join(root, rel))):
            if isinstance(node, ast.Import):
                if any(a.name == PACKAGE for a in node.names):
                    problems.append(f"{rel}:{node.lineno}  import {PACKAGE}")
            elif (isinstance(node, ast.ImportFrom)
                  and target(rel, node) == PACKAGE):
                helpers = [a.name for a in node.names
                           if a.name not in submodules]
                if helpers:
                    problems.append(f"{rel}:{node.lineno}  from {PACKAGE} "
                                    f"import {', '.join(helpers)}")
    return problems


def check_env_example(root):
    path = os.path.join(root, ".env.example")
    if not os.path.exists(path):
        return None, [".env.example not found"]
    with open(path, encoding="utf-8") as f:
        for line in f:
            key, sep, value = line.strip().partition("=")
            if sep and key.strip() == "DATABASE_URL":
                value = value.strip().strip("'\"")
                if "://" in value:
                    return False, [f"DATABASE_URL={value} is a URL; "
                                   "sqlite3.connect() needs a file path"]
                return True, [f"DATABASE_URL={value}"]
    return False, [".env.example has no DATABASE_URL line"]


# --------------------------------------------------------------------------
# Orchestrator
# --------------------------------------------------------------------------

def materialize(repo, ref, dest):
    if os.path.isdir(ref):
        shutil.copytree(ref, dest, ignore=COPY_IGNORE)
        return f"directory {os.path.abspath(ref)}"
    sha = subprocess.run(
        ["git", "-C", repo, "rev-parse", "--short", f"{ref}^{{commit}}"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    data = subprocess.run(
        ["git", "-C", repo, "archive", "--format=tar", sha],
        check=True, capture_output=True,
    ).stdout
    os.makedirs(dest)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        if hasattr(tarfile, "data_filter"):
            tar.extractall(dest, filter="data")
        else:
            tar.extractall(dest)
    return f"commit {sha}"


def clean_env(extra_strip):
    env = {k: v for k, v in os.environ.items()
           if k not in SETTING_VARS + SELECTOR_VARS + extra_strip}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def run_runtime(check, pristine, workdir, params, env, dotenv=None):
    src = os.path.join(workdir, f"run-{check}")
    shutil.copytree(pristine, src)
    if dotenv is not None:
        with open(os.path.join(src, ".env"), "w") as f:
            f.write(dotenv)
    out = os.path.join(workdir, f"{check}-result.json")
    params = dict(params, src=src)
    try:
        proc = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--worker", check,
             src, out, json.dumps(params)],
            cwd=src, env=env, capture_output=True, text=True, timeout=120,
        )
    except subprocess.TimeoutExpired:
        return {"_error": "timed out after 120s"}
    with open(os.path.join(workdir, f"{check}-log.txt"), "w") as f:
        f.write(proc.stdout + proc.stderr)
    if not os.path.exists(out):
        tail = (proc.stdout + proc.stderr).strip().splitlines()[-5:]
        return {"_error": "worker crashed: " + " | ".join(tail)}
    with open(out) as f:
        return json.load(f)


def main():
    if len(sys.argv) == 6 and sys.argv[1] == "--worker":
        worker(*sys.argv[2:])
        return 0

    parser = argparse.ArgumentParser(
        description=(__doc__ or "").split("\n\n")[0]
    )
    parser.add_argument("--repo", default=".",
                        help="path to the git repo (default: .)")
    parser.add_argument("--target", default="HEAD",
                        help="commit to check, or a directory such as . to "
                             "include uncommitted changes (default: HEAD)")
    parser.add_argument("--entry", action="append", metavar="FILE",
                        help="entry-point file (repeatable; default: app.py "
                             "and wsgi.py)")
    parser.add_argument("--prod-entry", default="wsgi.py",
                        help="the entry point production runs "
                             "(default: wsgi.py)")
    parser.add_argument("--config", action="append", metavar="NAME",
                        help="config name to build in C1 (repeatable; "
                             "default: development, production, testing)")
    parser.add_argument("--exclude", action="append", default=[],
                        metavar="GLOB",
                        help="extra files to leave out of B3c/B3d scans")
    parser.add_argument("--strip-env", action="append", default=[],
                        metavar="VAR",
                        help="extra environment variable to remove before "
                             "runtime checks (e.g. a custom config selector)")
    parser.add_argument("--keep", action="store_true",
                        help="keep the temp folder (copies and logs)")
    args = parser.parse_args()
    entries = args.entry or ["app.py", "wsgi.py"]
    configs = args.config or ["development", "production", "testing"]

    workdir = tempfile.mkdtemp(prefix="recipe-structure-")
    results = []  # (id, title, status, details)

    def record(check_id, title, ok, details):
        status = {True: "PASS", False: "FAIL", None: "SKIP"}[ok]
        results.append((check_id, title, status, details))

    try:
        pristine = os.path.join(workdir, "target")
        try:
            what = materialize(args.repo, args.target, pristine)
        except subprocess.CalledProcessError as exc:
            err = exc.stderr or ""
            if isinstance(err, bytes):
                err = err.decode(errors="replace")
            print(f"Could not read target '{args.target}': {err.strip()}")
            return 2
        print(f"target: {what}\n")

        files = python_files(pristine, DEFAULT_EXCLUDE + args.exclude)
        present, b1, b4a = check_entries_static(pristine, entries)
        top, unused = check_factory_static(pristine)
        env_reads = check_env_reads(pristine, files)
        root_imports = check_root_imports(pristine, files, entries)
        c6_ok, c6 = check_env_example(pristine)

        base_env = clean_env(args.strip_env)
        with_settings = dict(base_env, JWT_SECRET=TEST_SECRET)
        params = {"entries": entries, "prod_entry": args.prod_entry,
                  "configs": configs}

        def runtime(check, env, dotenv=None, extra=None):
            env = dict(env)
            src_db = os.path.join(workdir, f"run-{check}", "recipes.db")
            if "JWT_SECRET" in env:
                env["DATABASE_URL"] = src_db
            return run_runtime(check, pristine, workdir,
                               dict(params, **(extra or {})), env, dotenv)

        dotenv_db = os.path.join(workdir, "run-c2c3", "from-dotenv.db")
        runtime_results = {
            "b2": runtime("b2", with_settings),
            "b4b": runtime("b4b", with_settings),
            "c1": runtime("c1", with_settings),
            "c2c3": runtime(
                "c2c3", base_env,
                dotenv=f"JWT_SECRET={DOTENV_SECRET}\n"
                       f"DATABASE_URL={dotenv_db}\n",
                extra={"dotenv_db": dotenv_db}),
            "c4": runtime("c4", base_env),
            "c5": runtime("c5", with_settings),
        }
        merged = {}
        for check, res in runtime_results.items():
            if "_error" in res:
                ids = {"c2c3": ["C2", "C3"]}.get(check, [check.upper()])
                for check_id in ids:
                    merged[check_id] = {"ok": False,
                                        "detail": [res["_error"]]}
            else:
                merged.update(res)

        def rt(check_id, title):
            res = merged[check_id]
            record(check_id, title, res["ok"], res["detail"])

        record("B1", "entry points hold only startup code",
               (not b1) if present else None,
               b1 or [f"checked: {', '.join(present) or 'no entry files'}"])
        rt("B2", "entry points add nothing to the factory's app")
        record("B3a", f"{FACTORY_MODULE} holds imports and create_app only",
               not top, top)
        record("B3b", f"{FACTORY_MODULE} has no unused imports",
               not unused, unused)
        record("B3c", f"only {CONFIG_MODULE} reads the environment or .env",
               not env_reads, env_reads)
        record("B3d", "nothing imports helpers from the package root",
               not root_imports, root_imports)
        record("B4a", "no entry point names a config",
               (not b4a) if present else None, b4a)
        rt("B4b", f"{args.prod_entry} runs with DEBUG and TESTING off")
        rt("C1", "each config name gives the expected settings")
        rt("C2", "DATABASE_URL set only in .env reaches app.config")
        rt("C3", "JWT_SECRET set only in .env reaches app.config")
        rt("C4", "import works without settings; create_app fails clearly")
        rt("C5", "an unknown config name raises")
        record("C6", ".env.example shows DATABASE_URL as a file path",
               c6_ok if c6_ok is not None else False, c6)
    finally:
        if args.keep:
            print(f"Kept: {workdir}\n")
        else:
            shutil.rmtree(workdir, ignore_errors=True)

    for check_id, title, status, details in results:
        print(f"{status}  {check_id:<4} {title}")
        for line in details:
            print(f"            {line}")
    failed = sum(1 for r in results if r[2] == "FAIL")
    passed = sum(1 for r in results if r[2] == "PASS")
    print(f"\nSummary: {passed} passed, {failed} failed, "
          f"{len(results) - passed - failed} skipped.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())