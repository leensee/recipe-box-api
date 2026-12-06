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