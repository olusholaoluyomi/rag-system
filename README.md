# DocChat — RAG Document Chat System

A full-stack web app. Upload documents as admin, anyone can chat with them.

---

## What it does

- **Admin** uploads PDFs, Word docs, or text files via a drag-and-drop interface
- **Anyone** can open the chat tab and ask questions — grounded answers come back instantly
- Built on ChromaDB (vector search) + OpenAI (embeddings + GPT-4o-mini)

---

## Quick start

### 1. Install Python dependencies

```bash
pip install fastapi uvicorn python-multipart pypdf2 python-docx openai chromadb
```

### 2. Set your OpenAI API key

```bash
export OPENAI_API_KEY=sk-your-key-here
```

### 3. Start the backend

```bash
cd backend
python main.py
# → http://localhost:8000
```

### 4. Open the frontend

Just open `frontend/index.html` in your browser.

Or serve it properly:
```bash
python -m http.server 3000 --directory frontend
# → http://localhost:3000
```

---

## Admin credentials

| Field    | Value                               |
|----------|-------------------------------------|
| Email    | olusholaoluyomi@gmail.com           |
| Password | olusholaoluyomi@gmail.com$234       |

---

## Project structure

```
ragapp/
├── backend/
│   └── main.py          ← FastAPI server (auth, upload, chat)
├── frontend/
│   └── index.html       ← React app (single file, no build step)
├── start.sh             ← convenience start script
├── requirements.txt
└── README.md
```

---

## API endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | /health | — | Server status |
| POST | /auth/login | — | Get admin token |
| POST | /admin/upload | Admin | Upload a document |
| GET | /admin/documents | Admin | List all documents |
| DELETE | /admin/documents/{id} | Admin | Delete a document |
| GET | /documents | — | Public doc list |
| POST | /chat | — | Ask a question |

---

## Supported file types

- `.txt` — plain text
- `.md` — markdown
- `.pdf` — PDF documents
- `.docx` — Word documents

---

## Deploying

The backend is a standard FastAPI app. Deploy to:
- **Railway** — `railway up`
- **Render** — connect GitHub repo, set `OPENAI_API_KEY` env var
- **Fly.io** — `fly launch`
- **VPS** — run with `uvicorn main:app --host 0.0.0.0 --port 8000`

For the frontend, update the `API` variable in `index.html` to point to your deployed backend URL.

---

## Cost estimate

| Usage | Cost |
|-------|------|
| Index 100 pages | ~$0.01 |
| 100 chat questions | ~$0.05 |
| **Monthly (light use)** | **~$1–3** |
