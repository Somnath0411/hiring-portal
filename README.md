# Hiring Portal

A React + Vite hiring portal with a FastAPI backend and MySQL persistence.

## Backend setup

1. Create the MySQL database (the app creates its tables at startup):

   ```sql
   CREATE DATABASE hiringportal CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

   Give your MySQL user privileges on `hiringportal`.

2. In PowerShell, configure and install the backend:

   ```powershell
   cd backend
   Copy-Item .env.example .env
   # Edit .env and enter your MySQL username/password.
   # Also set JWT_SECRET to a random secret of at least 32 characters.
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
   ```

   The API is available at `http://localhost:8000`; interactive API documentation
   is at `http://localhost:8000/docs`. `GET /health` checks the database connection.

3. Create the first admin account in another terminal:

   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m app.create_user --role admin
   ```

   Follow the prompts. Create employee accounts with `--role employee`.
   Passwords are stored as Argon2 hashes.

The backend reads `backend/.env`; never commit that file. `MYSQL_DATABASE` defaults
to `hiringportal`. Set `VITE_API_URL` in the frontend environment if the API is
running somewhere other than `http://localhost:8000`.

### If you see `SyntaxError` in `site-packages\jose.py`

The backend depends on `python-jose`, not the separate package named `jose`.
Use the backend virtual environment for both installing dependencies and running
Uvicorn; do not run the global `uvicorn` command:

```powershell
cd backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

If using VS Code, select `backend\.venv\Scripts\python.exe` as the Python
interpreter.

## Frontend setup

```powershell
npm install
npm run dev
```

The app's data API calls go to FastAPI. Login tokens are signed and verified by
the backend; application and questionnaire records are stored in MySQL. The
resume file itself is not uploaded; the browser sends its filename and extracted
text for scoring.

## Features

- Admin: create role questionnaires, delete roles, review and rank applicants,
  and update application status.
- Employee: view open roles, take role-specific tests, submit profile details,
  and see application scores.
- Resume and quiz scoring are performed by the backend.
- AI question generation supports Anthropic, OpenAI, and Google Gemini. Keys are
  entered in the generation panel and used from the browser without being saved.
  Get a Google Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).
  Since browser-based generation exposes the key to the user's browser, do not
  use personal or production keys this way; move generation to the backend for
  production use.
