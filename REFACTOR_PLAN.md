# Refactor plan for recipe API

## Counted facts

- Distinct responsibilities currently in `app.py`: 18

## Acceptance list (public API contract)

1. POST /register with unique username
    - Expect: 201
    - Body: JSON with user_id, username
2. POST /register with duplicate username
    - Expect: 409
    - Body: JSON with error: username already exists
3. POST /login with valid username/password
    - Expect: 200
    - Body: JSON with a JWT token field
4. POST /login with invalid password
    - Expect: 401
    - Body: JSON with error: invalid username or password
5. GET /recipes
    - Expect: 200
    - Body: JSON dict of all public recipes
6. POST /recipes with valid JWT
    - Expect: 201
    - Body: JSON dict containing the newly created recipe
7. POST /recipes with invalid or expired JWT
    - Expect: 401
    - Body: Invalid or expired token
8. POST /recipes with missing JWT
    - Expect: 401
    - Body: JSON with missing token in Authorization header
9. PATCH /recipes/{id} with valid owner token
    - Expect: 200
    - Body: JSON dict containing the updated recipe
10. PATCH /recipes/{id} with valid non-owner token
    - Expect: 403
    - Body: JSON with error: you do not have permission to modify this recipe
11. PATCH /recipes/{id} with valid admin token
    - Expect: 200
    - Body: JSON dict containing the updated recipe
12. DELETE /recipes/{id} with valid owner token
    - Expect: 204
    - Body:
13. DELETE /recipes/{id} with valid non-owner token
    - Expect: 403
    - Body: JSON with error: you do not have permission to delete this recipe
14. DELETE /recipes/{id} with invalid recipe id
    - Expect: 404
    - Body: json with error: recipe with {id} not found

- Total acceptance items: 14

## Application factory refactor

- [x] Move Flask app into package `app/` with `app/__init__.py`.
- [x] Replace global `app = Flask(__name__)` with `create_app(config_name)` factory.
- [x] Register all routes and teardown handlers inside `create_app`.
- [x] Update `wsgi.py` to import `create_app` and build `app = create_app("development")`.
- [x] Verify behavior unchanged via smoke test: register → login → list recipes.
- [x] Confirm factory can create multiple independent app instances in a Python REPL.

## Config

- [x] Introduce Config base class and per-environment configs (`DevelopmentConfig`, `ProductionConfig`), and wire config selection into create_app so DEBUG and `DATABASE_URL` differ by environment.
- [x] Move `JWT_SECRET` and `DATABASE_URL` into environment variables loaded via `.env`; add `.env.example` and startup validation for required vars.

## Target package layout (incremental steps)

- [x] Move Flask app into package `app/` with `app/__init__.py`.
- [x] Introduce `create_app(config_name)` factory and register routes/teardown inside it.
- [x] Add `app/routes/recipes.py` with `recipes_bp` for all `/recipes` routes.
- [x] Add `app/routes/auth.py` with `auth_bp` for `/register` and `/login`.
- [ ] Move remaining non-auth/non-recipes routes into feature-specific blueprints.
- [ ] Further separate logic (auth, recipes, db, security) into dedicated modules.

Current high-level layout:

app/

  __init__.py       # application factory, root routes, teardown

  routes/
    auth.py         # auth_bp: /register, /login
    recipes.py      # recipes_bp: /recipes CRUD

  db.py             # get_db and DB setup

  security_utils.py # password hashing, token handling
  ...

## Blueprints refactor

- [x] Extract auth routes into `auth_bp` in `app/routes/auth.py`:
  - `POST /register`
  - `POST /login`
  - Register `auth_bp` in `create_app` with no URL prefix to keep paths `/register` and `/login`.

- [x] Extract recipe routes into `recipes_bp` in `app/routes/recipes.py`:
  - `GET /recipes`
  - `GET /recipes/<int:recipe_id>`
  - `POST /recipes`
  - `PATCH /recipes/<int:recipe_id>`
  - `DELETE /recipes/<int:recipe_id>`
  - Register `recipes_bp` in `create_app` with no URL prefix to keep all `/recipes...` paths unchanged.

- [x] Verify post-refactor behavior with smoke tests:
  - `POST /register` (201) → user JSON
  - `POST /login` (200) → JWT token
  - `GET /recipes` with and without `Authorization` → same public recipes as before.

- Counted facts:
  - Routes moved into blueprints: 7
  - Routes left in factory: 2 (`GET /` and one non-auth/non-recipes route)

## Longer-term refactor plan (future)

- [ ] Split feature areas into subpackages (example sketch, not current state)

  recipe_app/
    __init__.py

    auth/
      routes.py     # login, register endpoints
      logic.py      # password hashing, token handling

    recipes/
      routes.py     # recipe CRUD endpoints
      logic.py      # ownership + validation rules

    db/
      connection.py # get_db, DB setup
      models.py     # later: data structures / queries

    security/
      jwt_utils.py  # JWT encode/decode helpers
      permissions.py# is_admin, is_owner checks

- [ ] Gradually move logic from route functions into service-style modules (auth logic, recipes logic, etc.), keeping the punlic API contract unchanged.

## Give routes one job

### Phase 1 – Map responsibilities in `recipes` routes

- [x] Tag each line/chunk in `create_recipe` as __HTTP__, __business__, or __data__
- [x] Tag each line/chunk in `update_recipe` as __HTTP__, __business__, or __data__
- [x] Do a quick scan of all handlers in `recipes.py` and confirm all three responsibilities are present

---

### Phase 2 – Extract database access into `app/db.py`

- [x] Create `app/db.py`
- [x] Move `get_db()` from `app/__init__.py` into `app/db.py`
- [x] Move `close_db()` from `app/__init__.py` into `app/db.py`
- [x] In `app/db.py`, import `sqlite3`, `current_app`, and `g`
- [x] In `app/__init__.py` import `close_db` from `app.db`
- [x] Remove the old `get_db` and `close_db` definitions from `app/__init__.py`
- [x] Start the app and hit any endpoint to confirm no DB import/teardown errors

---

### Phase 3 – Extract recipe data access into a data layer

- [x] Create `app/models.py` with a `recipe_to_dict(row)` helper
- [x] Make `recipes.py` import and use `recipe_to_dict` from `app.models`
- [x] Create a `recipes`-focused data module (e.g. `app/recipe_data.py` or similar)
- [x] Move raw SQL for recipes (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) into this data module
- [x] Expose small functions like:
  - `[x] get_recipe_by_id(db, recipe_id)`
  - `[x] insert_recipe(db, data, user_id)`
  - `[x] update_recipe_row(db, recipe_id, fields, values)`
  - `[x] delete_recipe_row(db, recipe_id)`
- [x] Make routes call these helpers instead of writing SQL directly
- [x] Confirm no raw SQL for recipes remains in `routes/recipes.py`

---

### Phase 4 – Extract business rules into a recipe service

- [ ] Create `app/services/recipe_service.py`
- [ ] Move field validation logic for recipes (e.g. `RECIPE_FIELDS_ERROR` checks) into service functions
- [ ] Move permission logic that uses `can_modify_recipe` / ownership into service functions
- [ ] Move “nothing to update”, “recipe not found”, and other business decisions into the service layer
- [ ] Make the service functions __not__ depend on Flask (`request`, `jsonify`, `g`, status codes)
- [ ] Adjust `routes/recipes.py` to:
  - [ ] Read HTTP input (`request`, path params)
  - [ ] Call service functions
  - [ ] Turn service results into HTTP responses (`jsonify`, status codes)

---

### Phase 5 – Extract boundary checks into middleware

- [ ] Create `app/middleware.py`
- [ ] Move ownership/admin-related decorators and boundary checks from `app/__init__.py` into `middleware.py`
  - [ ] `login_required`
  - [ ] `admin_required`
  - [ ] Anything like `is_owner_or_admin` or `can_modify_recipe` (if present)
- [ ] Ensure middleware still uses `g.current_user` as before
- [ ] In `routes`, import decorators from `app.middleware` instead of `app.__init__`
- [ ] Confirm decorator behavior (auth required, admin-only, ownership checks) has __not__ changed

---

### Phase 6 – Keep API contract the same

- [ ] Do __not__ change:
  - [ ] URL paths
  - [ ] HTTP methods
  - [ ] Request body formats
  - [ ] Response JSON shapes
  - [ ] Status codes
- [ ] After refactor, compare before/after for one happy-path call (e.g. `GET /recipes`) and confirm:
  - [ ] Same status
  - [ ] Same JSON keys
  - [ ] Same semantics

---

### Phase 7 – Mid-unit smoke test

From a clean run of your app:

- [ ] Register a user  
  - [ ] `POST /register` returns `201` and user JSON
- [ ] Log in  
  - [ ] `POST /login` returns `200` and a Bearer token
- [ ] List recipes  
  - [ ] `GET /recipes` without auth returns `200` and public recipes list

Record in your notes:

- [ ] Exact status codes you observed
- [ ] One sample JSON response for `GET /recipes`

---

### Phase 8 – Count responsibilities left in `routes/recipes.py`

Scan `routes/recipes.py` and count:

- [ ] Number of __HTTP__ responsibilities left (request in, response out)
- [ ] Number of __business__ rules left (should be minimal or zero)
- [ ] Number of __data__ operations left (should be zero)

Confirm:

- [ ] No SQL strings in `routes/recipes.py`
- [ ] No `get_db()` calls in `routes/recipes.py`
- [ ] Only responsibility: glue between HTTP layer and service layer

---

### Phase 9 – Clean up and commit

- [ ] Run `git status` and review changed files
- [ ] Skim diffs for accidental API contract changes (paths, methods, status codes, JSON keys)
- [ ] Choose a clear commit message, e.g.  
  - `[ ] "Refactor recipes routes into service and data layers"`
- [ ] Commit your work

---
