#!/usr/bin/env python3
"""Refactor parity check for recipe-box-api.

Builds a throwaway copy of two versions of the API, sends both the same
scripted requests through Flask's test client, and compares:

  A1  the route list (method + rule)
  A2  every response: status, Content-Type, WWW-Authenticate and JSON body
  A3  the final recipes and users tables

Nothing in the repo is touched: each version is extracted with `git archive`
(or copied, if you pass a directory) into a temp folder with its own
database, and a fixed test JWT secret is used instead of your .env.

Run it with the project's virtualenv Python (Flask, PyJWT, python-dotenv):

    venv/bin/python compare_refactor.py
    venv/bin/python compare_refactor.py --candidate .            # uncommitted work
    venv/bin/python compare_refactor.py --approve 19c --approve "GET /recipes/mine"

Exit code: 0 = no unapproved differences, 1 = differences, 2 = harness error.
"""

import argparse
import io
import json
import os
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from typing import Any

TEST_SECRET = "parity-check-secret-not-a-real-key-0123456789abcdef"
USERS = {
    "alice": ("alice@example.com", "alice-password-1"),
    "bob": ("bob@example.com", "bob-password-1"),
    "root": ("root@example.com", "root-password-1"),
}
COPY_IGNORE = shutil.ignore_patterns(
    ".git", ".claude", "*.db", ".env", "venv", ".venv", "__pycache__"
)


# --------------------------------------------------------------------------
# Worker: runs inside one extracted version, with cwd set to that copy.
# --------------------------------------------------------------------------

def worker(src_dir, out_path):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path[:] = [src_dir] + [
        p for p in sys.path if os.path.abspath(p or ".") != script_dir
    ]

    import jwt  # pyright: ignore[reportMissingImports]
    from werkzeug.security import check_password_hash

    if os.path.exists("init_db.py"):  # the single-file version seeds this way
        runpy.run_path("init_db.py", run_name="__main__")

    import app as appmod

    application: Any
    if hasattr(appmod, "create_app"):
        application = appmod.create_app("development")
        db_path = application.config["DATABASE_URL"]
    else:
        application = getattr(appmod, "app")
        db_path = getattr(appmod, "DATABASE")
    db_path = os.path.abspath(db_path)

    # Same error handling for both versions: unhandled errors become 500s.
    application.config.update(
        DEBUG=False, TESTING=False, PROPAGATE_EXCEPTIONS=False
    )
    application.debug = False

    routes = sorted(
        f"{method} {rule.rule}"
        for rule in application.url_map.iter_rules()
        if rule.endpoint != "static"
        for method in rule.methods - {"HEAD", "OPTIONS"}
    )

    def describe_token(token):
        try:
            claims = jwt.decode(token, TEST_SECRET, algorithms=["HS256"])
        except jwt.PyJWTError as exc:
            return f"<undecodable token: {exc}>"
        expires_in = claims.get("exp", 0) - time.time()
        return {
            "sub": claims.get("sub"),
            "role": claims.get("role"),
            "expires_in_about_1h": 3500 <= expires_in <= 3700,
        }

    def normalize(obj):
        if isinstance(obj, dict):
            return {
                k: describe_token(v)
                if k == "token" and isinstance(v, str)
                else normalize(v)
                for k, v in obj.items()
            }
        if isinstance(obj, list):
            return [normalize(x) for x in obj]
        return obj

    def find_token(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k == "token" and isinstance(v, str):
                    return v
                found = find_token(v)
                if found:
                    return found
        return None

    client = application.test_client()
    rows = {}

    def call(row_id, label, method, path, token=None, **kwargs):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        resp = client.open(path, method=method, headers=headers, **kwargs)
        body = resp.get_json(silent=True)
        if body is None:
            body = resp.get_data(as_text=True)
        rows[row_id] = {
            "label": label,
            "request": f"{method} {path}"
            + (f"  json={json.dumps(kwargs['json'])}" if "json" in kwargs else ""),
            "status": resp.status_code,
            "content_type": resp.headers.get("Content-Type"),
            "www_authenticate": resp.headers.get("WWW-Authenticate"),
            "body": normalize(body),
        }
        return body

    def db_one(sql, params=()):
        conn = sqlite3.connect(db_path)
        try:
            row = conn.execute(sql, params).fetchone()
            conn.commit()
            return row
        finally:
            conn.close()

    def login(username, password):
        return {"username": username, "password": password}

    # ---- the request script (same order for both versions) -------------
    call("01", "index", "GET", "/")

    for row_id, name in (("02a", "alice"), ("02b", "bob"), ("02c", "root")):
        email, password = USERS[name]
        call(row_id, f"register {name}", "POST", "/register",
             json={"username": name, "email": email, "password": password})
    call("03", "register case-variant duplicate", "POST", "/register",
         json={"username": "ALICE", "email": "Alice@Example.COM",
               "password": "another-password-1"})
    call("04a", "register, no body", "POST", "/register")
    call("04b", "register, JSON list body", "POST", "/register", json=["x"])
    call("04c", "register, numeric password", "POST", "/register",
         json={"username": "carol", "email": "carol@example.com",
               "password": 123})

    alice_login = call("05a", "login alice", "POST", "/login",
                       json=login("alice", USERS["alice"][1]))
    call("06a", "login, wrong password", "POST", "/login",
         json=login("alice", "wrong-password"))
    call("06b", "login, unknown user", "POST", "/login",
         json=login("nobody", "whatever-password"))
    call("07a", "login, no body", "POST", "/login")
    call("07b", "login, empty object", "POST", "/login", json={})

    db_one("UPDATE users SET role = 'admin' WHERE username = 'root'")
    bob_login = call("05b", "login bob", "POST", "/login",
                     json=login("bob", USERS["bob"][1]))
    root_login = call("05c", "login root (promoted to admin)", "POST",
                      "/login", json=login("root", USERS["root"][1]))

    alice_t = find_token(alice_login) or "missing-token"
    bob_t = find_token(bob_login) or "missing-token"
    root_t = find_token(root_login) or "missing-token"
    alice_id = db_one("SELECT id FROM users WHERE username = 'alice'")[0]
    expired_t = jwt.encode(
        {"sub": str(alice_id), "role": "user", "exp": int(time.time()) - 60},
        TEST_SECRET, algorithm="HS256",
    )

    call("08", "list, anonymous", "GET", "/recipes")
    call("09a", "list, garbage token", "GET", "/recipes", token="garbage")
    call("09b", "list, expired token", "GET", "/recipes", token=expired_t)

    new_recipe = {"title": "Alice's private stew", "ingredients": "beans, stock",
                  "instructions": "Simmer.", "is_public": False}
    call("10", "create, no token", "POST", "/recipes", json=new_recipe)
    created = call("11", "create private recipe as alice", "POST", "/recipes",
                   token=alice_t, json=new_recipe)
    rid = created.get("id") if isinstance(created, dict) else None
    rid = rid or 999999
    call("12", "create, duplicate title", "POST", "/recipes",
         token=alice_t, json=new_recipe)
    call("13", "create, empty title", "POST", "/recipes",
         token=alice_t, json={"title": "", "ingredients": "x"})

    path = f"/recipes/{rid}"
    call("14a", "read private, anonymous", "GET", path)
    call("14b", "read private, as bob", "GET", path, token=bob_t)
    call("14c", "read private, as owner", "GET", path, token=alice_t)
    call("14d", "read private, as admin", "GET", path, token=root_t)
    call("15", "read missing recipe", "GET", "/recipes/999")

    call("16a", "list as bob", "GET", "/recipes", token=bob_t)
    call("16b", "list as alice", "GET", "/recipes", token=alice_t)
    call("16c", "list as admin", "GET", "/recipes", token=root_t)

    call("17", "update as non-owner", "PATCH", path, token=bob_t,
         json={"title": "Hijacked"})
    call("18a", "update, empty object", "PATCH", path, token=alice_t, json={})
    call("18b", "update, no known fields", "PATCH", path, token=alice_t,
         json={"foo": 1})
    call("18c", "update, duplicate title", "PATCH", path, token=alice_t,
         json={"title": "Shakshuka"})
    call("19a", "update as owner", "PATCH", path, token=alice_t,
         json={"title": "Alice's renamed stew"})
    call("19b", "update as admin", "PATCH", path, token=root_t,
         json={"instructions": "Simmer longer."})
    call("19c", "list mine as alice", "GET", "/recipes/mine", token=alice_t)

    call("20a", "delete as non-owner", "DELETE", path, token=bob_t)
    call("20b", "delete as owner", "DELETE", path, token=alice_t)
    call("20c", "read after delete", "GET", path, token=alice_t)
    # Last, because a version that accepts it adds a row to later listings.
    call("21", "create, whitespace-only title", "POST", "/recipes",
         token=alice_t, json={"title": "   ", "ingredients": "x"})
    call("22", "update, whitespace-only text", "PATCH", "/recipes/1",
         token=root_t, json={"ingredients": "   "})
    # ---- final database state ------------------------------------------
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        recipes = [dict(r) for r in conn.execute(
            "SELECT * FROM recipes ORDER BY id")]
        users = []
        for r in conn.execute(
            "SELECT id, username, email, role, password_hash "
            "FROM users ORDER BY id"
        ):
            known = USERS.get(r["username"], (None, None))[1]
            users.append({
                "id": r["id"], "username": r["username"],
                "email": r["email"], "role": r["role"],
                "password_verifies": bool(known)
                and check_password_hash(r["password_hash"], known),
            })
    finally:
        conn.close()

    with open(out_path, "w") as f:
        json.dump({"routes": routes, "rows": rows,
                   "db": {"recipes": recipes, "users": users},
                   "db_path": db_path}, f, indent=2)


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


def run_version(label, src, workdir):
    out = os.path.join(workdir, f"{label}-results.json")
    log = os.path.join(workdir, f"{label}-log.txt")
    env = dict(os.environ, JWT_SECRET=TEST_SECRET,
               DATABASE_URL=os.path.join(src, "recipes.db"),
               PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [sys.executable, os.path.abspath(__file__), "--worker", src, out],
        cwd=src, env=env, capture_output=True, text=True,
    )
    with open(log, "w") as f:
        f.write(proc.stdout + proc.stderr)
    if proc.returncode != 0:
        print(f"[{label}] the app could not be run. Output:\n")
        print(proc.stdout + proc.stderr)
        sys.exit(2)
    with open(out) as f:
        return json.load(f)


def short(value, limit=220):
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True)
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def compare(base, cand, approved):
    unapproved = approved_hits = 0

    def verdict(key):
        nonlocal unapproved, approved_hits
        if key in approved:
            approved_hits += 1
            return "APPROVED"
        unapproved += 1
        return "DIFF    "

    print("\nA1  Route list")
    b_routes, c_routes = set(base["routes"]), set(cand["routes"])
    if b_routes == c_routes:
        print(f"  PASS      {len(b_routes)} routes match")
    for r in sorted(b_routes - c_routes):
        print(f"  {verdict(r)}  removed  {r}")
    for r in sorted(c_routes - b_routes):
        print(f"  {verdict(r)}  added    {r}")

    print("\nA2  Responses")
    fields = ("status", "content_type", "www_authenticate", "body")
    for row_id in sorted(set(base["rows"]) | set(cand["rows"])):
        b = base["rows"].get(row_id)
        c = cand["rows"].get(row_id)
        ref = b or c
        title = f"{row_id:<4} {ref['label']:<34} {ref['request']}"
        if b == c:
            print(f"  PASS      {title}")
            continue
        print(f"  {verdict(row_id)}  {title}")
        for field in fields:
            bv = b.get(field) if b else "<not run>"
            cv = c.get(field) if c else "<not run>"
            if bv != cv:
                print(f"            {field}:")
                print(f"              baseline : {short(bv)}")
                print(f"              candidate: {short(cv)}")

    print("\nA3  Final database")
    for table in ("recipes", "users"):
        key = f"db.{table}"
        b_rows, c_rows = base["db"][table], cand["db"][table]
        if b_rows == c_rows:
            print(f"  PASS      {key} ({len(b_rows)} rows)")
            continue
        print(f"  {verdict(key)}  {key}")
        for i in range(max(len(b_rows), len(c_rows))):
            bv = b_rows[i] if i < len(b_rows) else "<missing>"
            cv = c_rows[i] if i < len(c_rows) else "<missing>"
            if bv != cv:
                print(f"              baseline : {short(bv)}")
                print(f"              candidate: {short(cv)}")

    print(f"\nSummary: {unapproved} unapproved difference(s), "
          f"{approved_hits} approved.")
    unused = set(approved) - set(base["rows"]) - set(cand["rows"]) \
        - b_routes - c_routes - {"db.recipes", "db.users"}
    if unused:
        print(f"Note: --approve values that matched nothing: {sorted(unused)}")
    return unapproved


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        worker(sys.argv[2], sys.argv[3])
        return 0

    description = (__doc__ or "").split("\n\n")[0]
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--repo", default=".",
                        help="path to the git repo (default: .)")
    parser.add_argument("--baseline", default="62b1783",
                        help="known-good commit (default: 62b1783, the last "
                             "single-file app.py)")
    parser.add_argument("--candidate", default="HEAD",
                        help="commit to check, or a directory such as . to "
                             "include uncommitted changes (default: HEAD)")
    parser.add_argument("--approve", action="append", default=[],
                        metavar="KEY",
                        help="accept a known difference: a row id (e.g. 19c), "
                             "a route (e.g. 'GET /recipes/mine'), or "
                             "db.recipes / db.users. Repeatable.")
    parser.add_argument("--keep", action="store_true",
                        help="keep the temp folder (copies, databases, "
                             "results, logs)")
    args = parser.parse_args()

    workdir = tempfile.mkdtemp(prefix="recipe-parity-")
    try:
        results = {}
        for label, ref in (("baseline", args.baseline),
                           ("candidate", args.candidate)):
            src = os.path.join(workdir, label)
            try:
                what = materialize(args.repo, ref, src)
            except subprocess.CalledProcessError as exc:
                err = exc.stderr or ""
                if isinstance(err, bytes):
                    err = err.decode(errors="replace")
                print(f"Could not read {label} '{ref}': {err.strip()}")
                return 2
            print(f"{label:<9}: {what}")
            results[label] = run_version(label, src, workdir)
        unapproved = compare(results["baseline"], results["candidate"],
                             set(args.approve))
    finally:
        if args.keep:
            print(f"\nKept: {workdir}")
        else:
            shutil.rmtree(workdir, ignore_errors=True)
    return 1 if unapproved else 0


if __name__ == "__main__":
    sys.exit(main())