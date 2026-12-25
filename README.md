<p align="center">
  <img src="frontend/public/favicon.svg" width="88" alt="SlideMind logo">
</p>

<h1 align="center">SlideMind AI</h1>

<p align="center">Describe the deck you need. SlideMind researches the topic, writes the slides and designs them.</p>

<p align="center">
  <a href="https://slide-mind-ai-delta.vercel.app"><b>Open the app</b></a> ·
  <a href="#features">Features</a> ·
  <a href="#run-it-on-your-computer">Run it yourself</a>
</p>

![The SlideMind start page](frontend/public/og.jpg)

## What it is

SlideMind is an open-source web app that turns a sentence, or your own documents, into a finished presentation. You can edit
the result by chatting, rehearse it, and take it away as PowerPoint, PDF or Google Slides.

It is built around one idea: **a slide should not say something nobody can back up.** SlideMind collects facts from your files
and from research first, then writes from those facts. Figures are checked against them, and when the material is thin, the slide
says less instead of making something up. It is still AI, so read your deck before you present it.

You can try it as a guest, without an account. The live site runs on free hosting, so the first visit can take about a minute
while the server wakes up.

## Features

### Make a deck
- **Start from a sentence** in chat, or fill in a form: audience, number of slides, length of the talk, depth, citation style and visual style.
- **Start from your files.** Attach PDF, Word, PowerPoint or text files, and pictures. Slides cite the passage they came from.
- **Web research** when you want it, with the sources listed.
- **Review the outline first.** Change the storyline before any slide is written.
- **Many languages**, including English, Hindi, Marathi, Bengali, Punjabi, Gujarati, Tamil, Telugu, Kannada, Malayalam, Spanish, French,
  German, Portuguese and Italian. The fonts for the Indian scripts are included.

### Design
- **19 visual styles** to choose from, each with its own type, colours and layout rules.
- **Your own brand.** Upload a `.pptx` template and new decks use its colours, fonts and logo.
- **Layouts that follow the content**: charts, diagrams, timelines, steps, comparison tables, 2×2 matrices, key figures, cards and quotes.
- **Pictures that fit.** Photos come from Pexels, Unsplash, Wikipedia and Wikimedia Commons, and are scored for relevance. If none is
  found, an AI-generated picture may be used. You can swap or remove any picture, or upload your own.

### Edit
- **Edit by chatting**: "make slide 3 shorter", "add a slide about pricing".
- **One-click changes** to a slide: shorter, simpler, more visual, or more data.
- **Edit directly**: titles, text, speaker notes, layouts and slide order.
- **Version history.** Every change made in chat is saved, and you can go back to an earlier version.

### Check and rehearse
- **Deck review.** A score with specific advice on clarity, story, timing, sources, audience fit and visual variety, and automatic fixes for common problems.
- **Rehearsal.** Practise out loud, or type what you would say, and get feedback on pace, filler words and the points you missed. Live
  dictation needs a browser with speech recognition, such as Chrome.
- **Presenter view** with speaker notes, the next slide and a timer.

### Share and export
- **PowerPoint**, with editable text, shapes and charts, plus animations.
- **PDF.**
- **Google Slides**, created in your own Google Drive.
- **A view-only link** that anyone can open without an account. It leaves out your speaker notes, and you can turn it off at any time.

### Accounts and privacy
- Sign in with **Google** or a **code sent by email**, or continue as a guest and keep your work when you sign in later.
- SlideMind can only reach the Google Drive files it created itself, and Google access tokens are stored encrypted.
- Download all your data, sign out everywhere, or delete your account from the settings.

## How a deck is made

1. **Material**: your documents, and web research if you asked for it.
2. **Fact sheet**: single facts, each linked to its source.
3. **Storyline**: one message per slide, which you can edit.
4. **Slides**: each message becomes the kind of slide that suits it.
5. **Checks**: figures are compared with the fact sheet, and filler or half-finished blocks are removed.
6. **Layout**: text is measured and fitted to the slide, with minimum sizes so it stays readable.
7. **Output**: the same layout draws the preview, the PowerPoint file, the PDF and the Google Slides version.

## Built with

| Part | Technology |
|---|---|
| Website | React, Vite, Tailwind CSS, Framer Motion |
| Server | Python, Flask, SQLAlchemy |
| AI | Google Gemini, with Groq as an optional backup for text |
| Database | PostgreSQL with pgvector (SQLite on your own computer) |
| Files | python-pptx, ReportLab, PyMuPDF, Google Slides API |
| Hosting | Vercel (website), Render (server), Neon (database) |

```
backend/
  agents/     the chat assistant that picks tools
  tools/      what it can do: research, write, edit, check, publish
  rag/        reading and searching uploaded documents
  services/   deck engine (services/deck), exports, sign-in, storage
  routes/     the API
  tests/
frontend/
  src/        pages, components and motion
  e2e/        browser tests
```

## Run it on your computer

You need Python 3.11+, Node.js 20+ and a free [Gemini API key](https://aistudio.google.com/apikey).

**1. Server**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
```

Create a file called `backend/.env`:

```
FLASK_ENV=development
GEMINI_API_KEY=your-key
```

Then start it with `python app.py`. It runs on http://localhost:5000 and keeps its data in a local SQLite file.

**2. Website**, in a second terminal

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

**With Docker**: instead of step 1, create `backend/.env` as above and run `docker compose up --build` in the main folder (Docker Compose 2.24
or newer). It starts the server with a PostgreSQL database. Then do step 2.

### Optional settings

Add these to `backend/.env`. Everything else has a default in [`backend/config.py`](backend/config.py).

| Setting | What it turns on |
|---|---|
| `PEXELS_API_KEY`, `UNSPLASH_ACCESS_KEY` | Stock photos. Both are free, and without them pictures come mostly from Wikipedia and Wikimedia |
| `GROQ_API_KEY` | A free backup for text when the Gemini quota runs out |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `TOKEN_ENCRYPTION_KEY` | Google sign-in and Google Slides (see below) |
| `BREVO_API_KEY`, `MAIL_FROM` | Sign-in codes by email |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | A check that visitors are human |
| `DATABASE_URL` | PostgreSQL instead of SQLite |
| `GEMINI_MODEL`, `PLANNER_MODEL` | Which Gemini models are used |

Never commit your `.env` file.

<details>
<summary><b>Set up Google sign-in and Google Slides</b></summary>

1. In the Google Cloud Console, create a project and enable the **Google Slides API** and the **Google Drive API**.
2. Set up the OAuth consent screen. While it is in testing mode, add yourself as a test user.
3. Create an OAuth client of type **Web application** with the redirect address `http://localhost:5000/api/auth/google/callback`.
   For a live site, also add your server's address followed by `/api/auth/google/callback`.
4. Put the client ID, client secret and redirect address in `backend/.env`.
5. Create the encryption key and save it as `TOKEN_ENCRYPTION_KEY`:
   `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`

SlideMind asks for two permissions: `presentations`, and `drive.file`, which covers only the files it creates.

</details>

## Tests

```bash
cd backend && python -m pytest tests                        # server
cd frontend && npm run build && npm run test:e2e            # website, in Chrome at desktop and phone size
```

The browser tests use a throwaway server (`frontend/e2e/server.py`), so they touch no real data, AI or email. Set `PYTHON` if `python`
is not the one with the server's packages. GitHub runs both sets on every pull request.

## Put it online

`render.yaml` sets up the server on Render, and `frontend/vercel.json` the website on Vercel. On free hosting, keep these in mind:

- **Files**: Render's free disk is wiped on every restart. `STORAGE_PROVIDER=database`, already set in `render.yaml`, keeps uploads in the
  database. For more room, use `s3` with `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY` of any S3-compatible service.
- **Database**: use Neon's free PostgreSQL. Render's own free database is deleted after 30 days.
- **Staying awake**: Render's free server sleeps after 15 minutes without visitors. A free job on cron-job.org that opens `/api/health` every
  10 minutes prevents that.

<details>
<summary><b>Backups and moving the database</b></summary>

**Back up**: in `backend/`, run `python scripts/backup.py save` and paste the database's external address (it stays hidden). It only reads,
checks the row counts, and saves one file in `SlideMind backups` in your home folder. The file holds user data, so keep it private and out of
the repository.

**Restore**: `python scripts/backup.py restore <file>` puts a backup into an empty database.

**Move**: suspend the web service, then in `backend/` run
`SOURCE_DATABASE_URL=... TARGET_DATABASE_URL=... python scripts/copy_database.py --backup backup.jsonl.gz`. When it prints
`All tables match.`, set the new `DATABASE_URL` in Render and resume the service.

</details>

## License

[MIT](LICENSE) © 2026 Sahil Hemant Thorve. The included fonts and icons keep their own licences, stored next to them in `backend/assets`.
