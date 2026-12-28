"""Akal Starter Web UI + Offline RAG Server.

Menjalankan Akal-1B (chat) dan Akal-Embed-Indo (RAG dokumen lokal)
secara offline di CPU tanpa GPU.
"""

from __future__ import annotations

import json
import os
import threading
import time
from email.parser import BytesParser
from email.policy import default as email_default
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import numpy as np
from huggingface_hub import hf_hub_download
from llama_cpp import Llama

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

BASE_DIR = Path(__file__).resolve().parent
INDEX_HTML_PATH = BASE_DIR / "index.html"
SAMPLE_DOC_PATH = BASE_DIR / "contoh_dokumen" / "panduan_umkm.txt"

CHAT_REPO = "akal-lm/Akal-1B-GGUF"
CHAT_FILE = "akal-1b-v3-q4_k_m.gguf"
EMBED_REPO = "akal-lm/Akal-Embed-GGUF"
EMBED_FILE = "akal-embed-indo-q4_k_m.gguf"

INFERENCE_LOCK = threading.Lock()


def resolve_threads() -> int:
    """Pilih jumlah thread CPU yang aman agar laptop tetap responsif."""
    cpu_count = os.cpu_count() or 4
    return max(2, min(4, cpu_count // 2 or 2))


def chunk_text(text: str, chunk_size: int = 450, overlap: int = 80) -> list[str]:
    """Pecah teks menjadi potongan kecil untuk pencarian semantik RAG."""
    cleaned = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if not cleaned:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        chunks.append(cleaned[start:end])
        if end == len(cleaned):
            break
        start = max(0, end - overlap)
    return chunks


def extract_text_from_bytes(filename: str, raw: bytes) -> str:
    """Ekstrak teks dari file .txt, .md, atau .pdf."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        if PdfReader is None:
            raise ValueError("Paket 'pypdf' belum terpasang untuk membaca PDF.")
        from io import BytesIO

        reader = PdfReader(BytesIO(raw))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    return raw.decode("utf-8", errors="replace")


def parse_multipart_file(content_type: str, body: bytes) -> tuple[str, bytes]:
    """Ambil nama file dan isi byte dari request multipart/form-data tanpa modul cgi."""
    raw_msg = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + body
    msg = BytesParser(policy=email_default).parsebytes(raw_msg)
    for part in msg.iter_parts():
        filename = part.get_filename()
        if filename:
            payload = part.get_payload(decode=True) or b""
            return filename, payload
    raise ValueError("File tidak ditemukan dalam unggahan.")


class AkalEngine:
    """Pengelola model Akal-1B, Akal-Embed-Indo, dan indeks dokumen lokal."""

    def __init__(self) -> None:
        threads = resolve_threads()
        print(f"[INFO] Menggunakan {threads} CPU threads.")

        print(f"[1/2] Menyiapkan {EMBED_FILE} dari Hugging Face ({EMBED_REPO})...")
        embed_path = hf_hub_download(repo_id=EMBED_REPO, filename=EMBED_FILE)
        self.embed_llm = Llama(
            model_path=embed_path,
            embedding=True,
            n_ctx=512,
            n_threads=threads,
            verbose=False,
        )

        print(f"[2/2] Menyiapkan {CHAT_FILE} dari Hugging Face ({CHAT_REPO})...")
        chat_path = hf_hub_download(repo_id=CHAT_REPO, filename=CHAT_FILE)
        self.chat_llm = Llama(
            model_path=chat_path,
            n_ctx=2048,
            n_threads=threads,
            verbose=False,
        )

        self.doc_name = "-"
        self.chunks: list[str] = []
        self.vectors: np.ndarray | None = None

        if SAMPLE_DOC_PATH.exists():
            sample_text = SAMPLE_DOC_PATH.read_text(encoding="utf-8")
            self.index_document(SAMPLE_DOC_PATH.name, sample_text)

    def _embed(self, texts: list[str]) -> np.ndarray:
        """Bangkitkan vektor embedding ternormalisasi L2."""
        rows: list[np.ndarray] = []
        with INFERENCE_LOCK:
            for item in texts:
                vec = np.asarray(self.embed_llm.embed(item), dtype=np.float32)
                norm = np.linalg.norm(vec)
                if norm > 0:
                    vec = vec / norm
                rows.append(vec)
        return np.vstack(rows) if rows else np.empty((0, 384), dtype=np.float32)

    def index_document(self, name: str, text: str) -> int:
        """Indeks dokumen baru ke memori RAG lokal."""
        chunks = chunk_text(text)
        if not chunks:
            raise ValueError("Dokumen kosong atau teks tidak dapat dibaca.")
        passages = [f"passage: {chunk}" for chunk in chunks]
        vectors = self._embed(passages)
        self.doc_name = Path(name).name
        self.chunks = chunks
        self.vectors = vectors
        return len(chunks)

    def search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        """Cari potongan dokumen paling relevan menggunakan cosine similarity."""
        if self.vectors is None or not self.chunks:
            return []
        q_vec = self._embed([f"query: {query}"])[0]
        scores = self.vectors @ q_vec
        top_idx = np.argsort(scores)[::-1][:top_k]
        return [
            {"text": self.chunks[int(i)], "score": float(scores[int(i)])}
            for i in top_idx
        ]

    def generate(self, user_prompt: str, mode: str) -> dict[str, Any]:
        """Jalankan inferensi Akal-1B (mode 'chat' atau 'rag')."""
        t0 = time.perf_counter()
        sources: list[dict[str, Any]] = []

        if mode == "rag":
            sources = self.search(user_prompt, top_k=3)
            context = "\n\n".join(
                f"[Kutipan {idx + 1}]: {item['text']}"
                for idx, item in enumerate(sources)
            )
            full_prompt = (
                "Jawablah pertanyaan berikut HANYA berdasarkan kutipan dokumen di bawah ini. "
                "Jika jawabannya tidak ada di dokumen, katakan dengan jujur bahwa informasi "
                "tersebut tidak ditemukan di dokumen.\n\n"
                f"{context}\n\n"
                f"Pertanyaan: {user_prompt}"
            )
        else:
            full_prompt = (
                "Kamu adalah Akal, asisten AI berbahasa Indonesia yang ramah, ringkas, dan jujur.\n\n"
                f"Pertanyaan: {user_prompt}"
            )

        gemma_prompt = (
            f"<start_of_turn>user\n{full_prompt}<end_of_turn>\n<start_of_turn>model\n"
        )

        with INFERENCE_LOCK:
            output = self.chat_llm(
                gemma_prompt,
                max_tokens=380,
                temperature=0.2,
                top_p=0.9,
                repeat_penalty=1.08,
                stop=["<end_of_turn>", "<eos>"],
            )

        reply = output["choices"][0]["text"].strip()
        return {
            "reply": reply,
            "sources": sources,
            "elapsed_s": time.perf_counter() - t0,
        }


ENGINE: AkalEngine | None = None


class RequestHandler(BaseHTTPRequestHandler):
    """HTTP Handler untuk UI web dan API lokal."""

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/" or self.path == "/index.html":
            html = INDEX_HTML_PATH.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if self.path == "/api/status":
            assert ENGINE is not None
            self._send_json(
                {"doc_name": ENGINE.doc_name, "chunks": len(ENGINE.chunks)}
            )
            return

        self._send_json({"error": "Endpoint tidak ditemukan"}, status=404)

    def do_POST(self) -> None:
        assert ENGINE is not None
        if self.path == "/api/chat":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
                message = str(data.get("message", "")).strip()
                mode = str(data.get("mode", "chat"))
                if not message:
                    self._send_json({"error": "Pesan tidak boleh kosong."}, status=400)
                    return
                result = ENGINE.generate(message, mode=mode)
                self._send_json(result)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=500)
            return

        if self.path == "/api/upload":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 20 * 1024 * 1024:
                    self._send_json({"error": "Ukuran file harus antara 1 byte hingga 20 MB."}, status=400)
                    return
                body = self.rfile.read(length)
                content_type = self.headers.get("Content-Type", "")
                filename, raw_bytes = parse_multipart_file(content_type, body)
                text = extract_text_from_bytes(filename, raw_bytes)
                count = ENGINE.index_document(filename, text)
                self._send_json(
                    {"doc_name": ENGINE.doc_name, "chunks": count}
                )
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        self._send_json({"error": "Endpoint tidak ditemukan"}, status=404)

    def log_message(self, format: str, *args: Any) -> None:
        """Ringkas log akses HTTP."""
        print(f"[HTTP] {self.address_string()} - {format % args}")


def main() -> None:
    global ENGINE
    ENGINE = AkalEngine()
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), RequestHandler)
    print(f"\n[SIAP] Buka browser ke: http://127.0.0.1:{port}\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[INFO] Server dihentikan.")
        server.server_close()


if __name__ == "__main__":
    main()
