"""
backend/main.py — RAG System API
Admin upload at /admin  (protected by login)
Public chat at /chat    (open to everyone)
"""

import os, io, re, uuid, hashlib, json
from pathlib import Path
from typing import List, Optional
from datetime import datetime

from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel

import chromadb
from chromadb.utils import embedding_functions
from openai import OpenAI

# ── Auth config ──────────────────────────────────────────────────────────────
ADMIN_EMAIL    = "olusholaoluyomi@gmail.com"
ADMIN_PASSWORD = "olusholaoluyomi@gmail.com$234"
SECRET_TOKEN   = hashlib.sha256(ADMIN_PASSWORD.encode()).hexdigest()

# ── OpenAI ───────────────────────────────────────────────────────────────────
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
EMBED_MODEL    = "text-embedding-3-small"
CHAT_MODEL     = "gpt-4o-mini"

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(title="RAG Document Chat API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer(auto_error=False)

# ── ChromaDB ──────────────────────────────────────────────────────────────────
CHROMA_DIR = "./chroma_db"
_chroma_client: Optional[chromadb.PersistentClient] = None
_collection = None

def get_collection():
    global _chroma_client, _collection
    if _collection is None:
        if not OPENAI_API_KEY:
            raise HTTPException(500, "OPENAI_API_KEY not set on server.")
        _chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)
        ef = embedding_functions.OpenAIEmbeddingFunction(
            api_key=OPENAI_API_KEY, model_name=EMBED_MODEL
        )
        _collection = _chroma_client.get_or_create_collection(
            name="documents",
            embedding_function=ef,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection

# ── In-memory document registry ───────────────────────────────────────────────
# { doc_id: { name, size, uploaded_at, chunk_count } }
DOC_REGISTRY: dict = {}
REGISTRY_FILE = "./doc_registry.json"

def load_registry():
    global DOC_REGISTRY
    if Path(REGISTRY_FILE).exists():
        DOC_REGISTRY = json.loads(Path(REGISTRY_FILE).read_text())

def save_registry():
    Path(REGISTRY_FILE).write_text(json.dumps(DOC_REGISTRY, indent=2))

load_registry()

# ── Auth helpers ──────────────────────────────────────────────────────────────
def require_admin(creds: HTTPAuthorizationCredentials = Depends(security)):
    if not creds or creds.credentials != SECRET_TOKEN:
        raise HTTPException(401, "Unauthorized — admin login required.")
    return True

# ── Text extraction ───────────────────────────────────────────────────────────
def extract_text(filename: str, content: bytes) -> str:
    ext = Path(filename).suffix.lower()

    if ext == ".txt" or ext == ".md":
        return content.decode("utf-8", errors="ignore")

    if ext == ".pdf":
        try:
            import PyPDF2
            reader = PyPDF2.PdfReader(io.BytesIO(content))
            pages = [p.extract_text() or "" for p in reader.pages]
            return "\n\n".join(pages)
        except Exception as e:
            raise HTTPException(400, f"Could not parse PDF: {e}")

    if ext in (".docx",):
        try:
            from docx import Document
            doc = Document(io.BytesIO(content))
            return "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
        except Exception as e:
            raise HTTPException(400, f"Could not parse DOCX: {e}")

    raise HTTPException(400, f"Unsupported file type: {ext}. Use .txt .md .pdf .docx")

# ── Chunker ───────────────────────────────────────────────────────────────────
def chunk_text(text: str, chunk_chars=1800, overlap=200) -> List[str]:
    text = re.sub(r"\n{3,}", "\n\n", text.strip())
    chunks, start = [], 0
    while start < len(text):
        end = start + chunk_chars
        if end < len(text):
            b = text.rfind(". ", start, end)
            if b > start + chunk_chars // 2:
                end = b + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end - overlap
    return chunks

# ── Models ────────────────────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    email: str
    password: str

class ChatRequest(BaseModel):
    message: str
    history: List[dict] = []  # [{ role, content }]

class DeleteRequest(BaseModel):
    doc_id: str

# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    col = get_collection()
    return {
        "status": "ok",
        "chunks_indexed": col.count(),
        "documents": len(DOC_REGISTRY),
    }

@app.post("/auth/login")
def login(req: LoginRequest):
    if req.email.strip() != ADMIN_EMAIL or req.password.strip() != ADMIN_PASSWORD:
        raise HTTPException(401, "Invalid credentials.")
    return {
        "token": SECRET_TOKEN,
        "email": ADMIN_EMAIL,
        "message": "Login successful",
    }

@app.post("/admin/upload")
async def upload_document(
    file: UploadFile = File(...),
    _: bool = Depends(require_admin),
):
    content  = await file.read()
    text     = extract_text(file.filename, content)

    if not text.strip():
        raise HTTPException(400, "Document appears to be empty.")

    doc_id = str(uuid.uuid4())
    chunks = chunk_text(text)

    col = get_collection()
    col.upsert(
        ids       = [f"{doc_id}_{i}" for i in range(len(chunks))],
        documents = chunks,
        metadatas = [{"doc_id": doc_id, "filename": file.filename, "chunk_index": i}
                     for i in range(len(chunks))],
    )

    DOC_REGISTRY[doc_id] = {
        "name":        file.filename,
        "size":        len(content),
        "uploaded_at": datetime.utcnow().isoformat(),
        "chunk_count": len(chunks),
    }
    save_registry()

    return {
        "doc_id":      doc_id,
        "filename":    file.filename,
        "chunks":      len(chunks),
        "characters":  len(text),
        "message":     f"'{file.filename}' indexed successfully.",
    }

@app.get("/admin/documents")
def list_documents(_: bool = Depends(require_admin)):
    return {"documents": [
        {"doc_id": k, **v} for k, v in DOC_REGISTRY.items()
    ]}

@app.delete("/admin/documents/{doc_id}")
def delete_document(doc_id: str, _: bool = Depends(require_admin)):
    if doc_id not in DOC_REGISTRY:
        raise HTTPException(404, "Document not found.")
    col = get_collection()
    # Delete all chunks for this doc
    results = col.get(where={"doc_id": doc_id})
    if results["ids"]:
        col.delete(ids=results["ids"])
    del DOC_REGISTRY[doc_id]
    save_registry()
    return {"message": f"Document deleted.", "doc_id": doc_id}

@app.get("/documents")
def public_document_list():
    """Public endpoint — shows document names only (no admin needed)."""
    return {"documents": [
        {"name": v["name"], "uploaded_at": v["uploaded_at"]}
        for v in DOC_REGISTRY.values()
    ]}

@app.post("/chat")
def chat(req: ChatRequest):
    """Public endpoint — anyone can chat with the indexed documents."""
    col = get_collection()
    if col.count() == 0:
        return {"answer": "No documents have been uploaded yet. Please check back later.", "sources": []}

    # Retrieve
    results = col.query(
        query_texts=[req.message],
        n_results=min(5, col.count()),
        include=["documents", "metadatas", "distances"],
    )

    chunks   = results["documents"][0]
    metas    = results["metadatas"][0]
    dists    = results["distances"][0]

    sources = []
    context_parts = []
    for doc, meta, dist in zip(chunks, metas, dists):
        score = round(1 - dist, 3)
        sources.append({"filename": meta.get("filename", "unknown"), "score": score})
        context_parts.append(f"[From: {meta.get('filename','?')} | relevance: {score}]\n{doc}")

    context = "\n\n---\n\n".join(context_parts)

    SYSTEM = """You are a helpful assistant that answers questions about uploaded documents.

Rules:
- Answer using ONLY the context provided. Be clear and concise.
- If the answer is not in the context, say: "I don't have that information in the uploaded documents."
- Never invent facts. If partially answered, say what you know and note the gap.
- Be conversational and friendly. Use bullet points for lists.
- Mention the source document when relevant."""

    messages = [{"role": "system", "content": SYSTEM}]

    # Include previous conversation turns
    for turn in req.history[-6:]:  # last 3 exchanges
        messages.append({"role": turn["role"], "content": turn["content"]})

    messages.append({
        "role": "user",
        "content": f"CONTEXT FROM DOCUMENTS:\n\n{context}\n\nQUESTION: {req.message}"
    })

    client = OpenAI(api_key=OPENAI_API_KEY)
    resp   = client.chat.completions.create(
        model=CHAT_MODEL, messages=messages, temperature=0.2, max_tokens=600
    )

    return {
        "answer":  resp.choices[0].message.content.strip(),
        "sources": sources,
    }

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    print(f"\n  RAG API → http://localhost:{port}")
    print(f"  API Docs → http://localhost:{port}/docs\n")
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
