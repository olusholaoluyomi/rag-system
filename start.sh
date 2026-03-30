#!/bin/bash
# start.sh — Start the RAG system

set -e

echo ""
echo "╔══════════════════════════════════════╗"
echo "║        DocChat RAG System            ║"
echo "╚══════════════════════════════════════╝"
echo ""

# Check API key
if [ -z "$OPENAI_API_KEY" ]; then
  echo "⚠️  OPENAI_API_KEY is not set."
  echo ""
  read -p "   Paste your OpenAI API key (sk-...): " key
  export OPENAI_API_KEY="$key"
  echo ""
fi

echo "✓  API key set"
echo ""

# Install deps if needed
pip install fastapi uvicorn python-multipart pypdf2 python-docx openai chromadb -q --break-system-packages 2>/dev/null || \
pip install fastapi uvicorn python-multipart pypdf2 python-docx openai chromadb -q 2>/dev/null
echo "✓  Dependencies ready"
echo ""

# Start server
cd backend
echo "  Backend → http://localhost:8000"
echo "  API Docs → http://localhost:8000/docs"
echo ""
echo "  Open frontend/index.html in your browser"
echo "  OR serve it with:  python -m http.server 3000 --directory ../frontend"
echo ""
echo "  Admin login:"
echo "  Email:    olusholaoluyomi@gmail.com"
echo "  Password: olusholaoluyomi@gmail.com\$234"
echo ""
echo "  Press Ctrl+C to stop"
echo ""

python main.py
