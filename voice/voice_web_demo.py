#!/usr/bin/env python3
"""
voice_web_demo.py — Akal-Voice-ID Local Offline Web UI (Zero-Framework Stdlib Server)
Buka http://localhost:8010 untuk mencoba TTS Bahasa Indonesia & 5-Second Voice Cloning secara offline.
"""

import base64
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import soundfile as sf
from akal_voice_cli import AkalVoiceEngine, VOICES_DIR

PORT = int(os.environ.get("AKAL_VOICE_PORT", "8010"))
LLM_URL = os.environ.get("AKAL_LLM_URL", "http://127.0.0.1:8080/v1/chat/completions")
LLM_MODEL = os.environ.get("AKAL_LLM_MODEL", "akal-lm/Akal-1B-GGUF:Q4_K_M")
OLLAMA_BASE = os.environ.get("AKAL_OLLAMA_BASE", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.environ.get("AKAL_OLLAMA_MODEL", "akal-1b")
MODELS_DIR = Path(os.environ.get("AKAL_MODELS_DIR", str(Path.home() / ".akal-models")))
LLM_GGUF_FILE = "akal-1b-q4_k_m.gguf"
LLM_GGUF_URL = os.environ.get("AKAL_LLM_DOWNLOAD_URL", "https://huggingface.co/akal-lm/Akal-1B-GGUF/resolve/main/" + LLM_GGUF_FILE)
SYSTEM_PROMPT = os.environ.get("AKAL_SYSTEM_PROMPT", "Kamu adalah Akal, asisten AI ramah yang selalu menjawab dalam Bahasa Indonesia yang singkat, jelas, dan natural. Jawabanmu akan dibacakan sebagai suara, jadi jangan pakai markdown, tabel, simbol, atau daftar yang rumit.")
ENGINE = None


def get_engine() -> AkalVoiceEngine:
    global ENGINE
    if ENGINE is None:
        print("[Akal-Voice-Web] Memuat engine Akal-Voice-ID (offline CPU)...")
        ENGINE = AkalVoiceEngine()
    return ENGINE


def _get_json(url: str, timeout: float = 2.0):
    req = urllib.request.Request(url, headers={"User-Agent": "akal-voice-studio"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8-sig"))


def _openai_models_url(chat_url: str) -> str:
    if chat_url.endswith("/chat/completions"):
        return chat_url[: -len("/chat/completions")] + "/models"
    return chat_url.rstrip("/") + "/models"


def detect_llm() -> dict:
    # Cek Akal-1B via endpoint OpenAI-compatible (llama.cpp, LM Studio, Ollama /v1, dsb.)
    detail = ""
    try:
        data = _get_json(_openai_models_url(LLM_URL), timeout=2.0)
        names = [m.get("id") for m in (data.get("data") or []) if isinstance(m, dict) and m.get("id")]
        if names:
            model = LLM_MODEL if LLM_MODEL in names else names[0]
            return {"available": True, "backend": "openai-compatible", "model": model, "chat_url": LLM_URL, "detail": LLM_URL}
        detail = "Endpoint " + LLM_URL + " aktif, tetapi tidak ada model yang tersedia."
    except Exception as e:
        detail = "Endpoint " + LLM_URL + " tidak terjangkau (" + str(e) + ")."
    # Jalur resmi install.sh akal-starter: Ollama dengan model akal-1b
    try:
        tags = _get_json(OLLAMA_BASE + "/api/tags", timeout=1.5)
        names = [str(m.get("name") or m.get("model") or "") for m in (tags.get("models") or []) if isinstance(m, dict)]
        match = next((n for n in names if n == OLLAMA_MODEL or n.startswith(OLLAMA_MODEL + ":")), None)
        if match:
            return {"available": True, "backend": "ollama", "model": match, "chat_url": OLLAMA_BASE + "/v1/chat/completions", "detail": OLLAMA_BASE}
    except Exception:
        pass
    return {"available": False, "backend": None, "model": None, "chat_url": None, "detail": detail}


_DL_LOCK = threading.Lock()
_DL = {"status": "idle", "phase": "", "downloaded": 0, "total": 0, "message": "", "error": ""}
_DL_THREAD = None


def _dl_snapshot() -> dict:
    with _DL_LOCK:
        return dict(_DL)


def _set_dl(**kw):
    with _DL_LOCK:
        _DL.update(kw)


def llm_status_payload() -> dict:
    info = detect_llm()
    return {
        "available": bool(info.get("available")),
        "backend": info.get("backend"),
        "model": info.get("model"),
        "detail": info.get("detail") or "",
        "download": _dl_snapshot(),
    }


def _create_ollama_model(models_dir: Path):
    # Best-effort: daftarkan GGUF yang sudah diunduh sebagai model Ollama (akal-1b)
    ollama = shutil.which("ollama")
    if not ollama:
        return False, "Ollama tidak ditemukan di PATH."
    modelfile_src = Path(__file__).resolve().parent.parent / "ollama" / "Modelfile.akal-1b"
    if not modelfile_src.is_file():
        return False, "Modelfile.akal-1b tidak ditemukan di folder ollama/ repo."

    def ollama_alive() -> bool:
        try:
            return subprocess.run([ollama, "list"], capture_output=True, timeout=8).returncode == 0
        except Exception:
            return False

    if not ollama_alive():
        try:
            subprocess.Popen(
                [ollama, "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
        except Exception as e:
            return False, "Gagal menjalankan ollama serve: " + str(e)
        for _ in range(20):
            time.sleep(0.5)
            if ollama_alive():
                break
        else:
            return False, "Daemon Ollama tidak merespons."

    modelfile = models_dir / "Modelfile.akal-1b"
    try:
        shutil.copyfile(modelfile_src, modelfile)
        r = subprocess.run(
            [ollama, "create", OLLAMA_MODEL, "-f", str(modelfile)],
            cwd=str(models_dir),
            capture_output=True,
            text=True,
            timeout=600,
        )
    except Exception as e:
        return False, "Gagal menjalankan ollama create: " + str(e)
    if r.returncode != 0:
        return False, "ollama create gagal: " + (r.stderr or r.stdout or "").strip()[:300]
    return True, "Model '" + OLLAMA_MODEL + "' siap dipakai lewat Ollama."


def _llm_download_worker():
    target = MODELS_DIR / LLM_GGUF_FILE
    part = target.with_name(target.name + ".part")
    try:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        if target.is_file() and target.stat().st_size > 0:
            size = target.stat().st_size
            _set_dl(status="finalizing", phase="Memeriksa model yang sudah terunduh...", downloaded=size, total=size, error="")
        else:
            _set_dl(status="downloading", phase="Mengunduh model Akal-1B", downloaded=0, total=0, error="", message="")
            req = urllib.request.Request(LLM_GGUF_URL, headers={"User-Agent": "akal-voice-studio"})
            with urllib.request.urlopen(req, timeout=60) as resp, open(part, "wb") as f:
                total = int(resp.headers.get("Content-Length") or 0)
                done = 0
                _set_dl(total=total)
                while True:
                    chunk = resp.read(1024 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    _set_dl(downloaded=done)
            os.replace(part, target)
        _set_dl(status="finalizing", phase="Menyiapkan model di Ollama...")
        ok, msg = _create_ollama_model(MODELS_DIR)
        if ok:
            _set_dl(status="done", phase="", message=msg)
        else:
            _set_dl(
                status="downloaded",
                phase="",
                message="Model tersimpan di " + str(target) + ". " + msg
                + " Pasang Ollama dari https://ollama.com lalu klik Cek Ulang / Pasang Ulang ke Ollama, atau jalankan manual: ollama create "
                + OLLAMA_MODEL + " -f ollama/Modelfile.akal-1b",
            )
    except Exception as e:
        _set_dl(status="error", phase="", error=str(e))


HTML_PAGE = r"""<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Akal-Voice-ID | Studio TTS & Voice Cloning Offline</title>
  <style>
    :root {
      --bg: #EEF4FC; --surface: #FFFFFF; --ink: #141B29; --soft: #43526B;
      --accent: #1D6FE8; --sun: #FFD166; --coral: #FFE4EC;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; font-family: system-ui, -apple-system, sans-serif;
      background: var(--bg); color: var(--ink); padding: 24px 16px;
      background-image: radial-gradient(rgba(20,27,41,.12) 1px, transparent 1px);
      background-size: 22px 22px;
    }
    .wrap { max-width: 720px; margin: 0 auto; }
    .card {
      background: var(--surface); border: 2px solid var(--ink);
      border-radius: 20px; box-shadow: 5px 5px 0 var(--ink); padding: 24px;
    }
    .badge {
      display: inline-block; padding: 4px 12px; border: 2px solid var(--ink);
      border-radius: 999px; background: var(--sun); font-size: 13px; font-weight: 700;
    }
    h1 { margin: 12px 0 6px; font-size: 28px; }
    p.sub { margin: 0 0 20px; color: var(--soft); }
    label { display: block; font-weight: 700; margin: 14px 0 6px; font-size: 14px; }
    textarea, select, input[type="file"], input[type="range"], input[type="text"] {
      width: 100%; font: inherit; padding: 10px 12px;
      border: 2px solid var(--ink); border-radius: 12px; background: #FFF;
    }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    button {
      margin-top: 18px; width: 100%; min-height: 48px; cursor: pointer;
      border: 2px solid var(--ink); border-radius: 999px;
      background: var(--accent); color: #FFF; font-weight: 700; font-size: 15px;
      box-shadow: 3px 3px 0 var(--ink);
    }
    button:disabled { opacity: 0.6; cursor: wait; }
    .out {
      margin-top: 20px; padding: 16px; border: 2px dashed var(--ink);
      border-radius: 14px; background: #F7FAFF; display: none;
    }
    .meta { font-size: 13px; color: var(--soft); margin-bottom: 10px; }
    audio { width: 100%; }
    .chat-log { display: flex; flex-direction: column; gap: 10px; margin: 14px 0; max-height: 360px; overflow-y: auto; }
    .msg { padding: 10px 14px; border: 2px solid var(--ink); border-radius: 14px; max-width: 88%; white-space: pre-wrap; word-wrap: break-word; font-size: 14px; line-height: 1.45; }
    .msg.user { align-self: flex-end; background: var(--accent); color: #FFF; }
    .msg.assistant { align-self: flex-start; background: var(--coral); }
    .msg.assistant audio { margin-top: 8px; display: block; }
    .msg.err { align-self: flex-start; background: #FFE0E0; }
    .hint { font-size: 12px; color: var(--soft); margin-top: 6px; }
    .linkbtn { margin-top: 10px; width: auto; min-height: 0; padding: 6px 14px; font-size: 13px; background: #FFF; color: var(--ink); box-shadow: 2px 2px 0 var(--ink); }
    .llm-status { margin: 12px 0 8px; padding: 8px 12px; border: 2px solid var(--ink); border-radius: 10px; font-size: 13.5px; font-weight: 700; background: #F1F5FB; }
    .llm-ok { background: #E3F8EA; }
    .llm-bad { background: #FFF1D6; }
    .llm-install { margin: 8px 0 14px; padding: 14px; border: 2px dashed var(--ink); border-radius: 14px; background: #FFF9EC; font-size: 14px; }
    .pbar { height: 14px; border: 2px solid var(--ink); border-radius: 999px; background: #FFF; overflow: hidden; margin-top: 10px; }
    .pbar-fill { height: 100%; width: 0%; background: var(--accent); transition: width 0.3s ease; }
    @media (max-width: 600px) { .row { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <span class="badge">Akal LM Research Initiative · 100% Offline CPU</span>
      <h1>Akal-Voice-ID Studio</h1>
      <p class="sub">Text-to-Speech Bahasa Indonesia &amp; Islami + 5-Second Voice Cloning lokal tanpa internet.</p>

      <label for="text">Teks Bahasa Indonesia / Islami (Mendukung SSML)</label>
      <textarea id="text" rows="4">Assalamualaikum warahmatullahi wabarakatuh. Suhu ruangan 28°C dengan kelembaban 65%, total tagihan Rp 250.000 pukul 08:30 WIB.</textarea>
      <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;align-items:center;">
        <span style="font-size:11.5px;color:#94a3b8;">SSML Cepat:</span>
        <button type="button" onclick="insertSSML('break')" style="width:auto;margin:0;padding:4px 9px;font-size:11.5px;border-radius:999px;background:#1e293b;border:1px solid #334155;">+ Jeda 0.6s</button>
        <button type="button" onclick="insertSSML('prosody')" style="width:auto;margin:0;padding:4px 9px;font-size:11.5px;border-radius:999px;background:#1e293b;border:1px solid #334155;">+ Pelan &amp; Tegas</button>
        <button type="button" onclick="insertSSML('digits')" style="width:auto;margin:0;padding:4px 9px;font-size:11.5px;border-radius:999px;background:#1e293b;border:1px solid #334155;">+ Eja Angka</button>
        <button type="button" onclick="insertSSML('ar')" style="width:auto;margin:0;padding:4px 9px;font-size:11.5px;border-radius:999px;background:#1e293b;border:1px solid #334155;">+ Arab</button>
        <button type="button" onclick="insertSSML('whisper')" style="width:auto;margin:0;padding:4px 9px;font-size:11.5px;border-radius:999px;background:#1e293b;border:1px solid #334155;">[whisper]</button>
        <button type="button" onclick="insertSSML('excited')" style="width:auto;margin:0;padding:4px 9px;font-size:11.5px;border-radius:999px;background:#1e293b;border:1px solid #334155;">[excited]</button>
        <button type="button" onclick="insertSSML('calm')" style="width:auto;margin:0;padding:4px 9px;font-size:11.5px;border-radius:999px;background:#1e293b;border:1px solid #334155;">[calm]</button>
        <button type="button" onclick="insertSSML('laugh')" style="width:auto;margin:0;padding:4px 9px;font-size:11.5px;border-radius:999px;background:#1e293b;border:1px solid #334155;">[laugh]</button>
        <button type="button" onclick="insertSSML('sample')" style="width:auto;margin:0;padding:4px 9px;font-size:11.5px;border-radius:999px;background:#312e81;border:1px solid #4f46e5;">Isi Contoh SSML</button>
      </div>

      <div class="row">
        <div>
          <label for="voice">Preset Suara</label>
          <select id="voice">
            <option value="akal_v2_neutral" selected>Akal-Voice v2 Indonesian (Terbaru)</option>
            <option value="id">Indonesian v1 Default (id)</option>
          </select>
        </div>
        <div>
          <label for="temp">Temperature (<span id="temp-val">0.65</span>)</label>
          <input id="temp" type="range" min="0.45" max="0.90" step="0.05" value="0.65">
        </div>
      </div>

      <label for="ref">Opsional: Upload Sampel Audio 5-10 Detik untuk Voice Cloning (.wav / .ogg / .mp3)</label>
      <input id="ref" type="file" accept="audio/*">

      <button id="go" type="button">Buat Suara Sekarang</button>

      <div id="out" class="out">
        <div id="meta" class="meta"></div>
        <audio id="player" controls></audio>
      </div>
    </div>

    <div class="card" style="margin-top:24px">
      <span class="badge" style="background:var(--coral)">Chat Akal-1B + Suara</span>
      <h1 style="font-size:22px">Ngobrol dengan Akal-1B</h1>
      <p class="sub">Pertanyaan dikirim ke Akal-1B (llama.cpp / Ollama lokal), lalu jawabannya dibacakan dengan Akal-Voice-ID.</p>

      <div id="llm-status" class="llm-status">Memeriksa Akal-1B...</div>
      <div id="llm-install" class="llm-install" style="display:none">
        <div id="llm-install-msg">Akal-1B belum terpasang atau belum berjalan. Unduh model resmi Akal-1B (~769 MB) untuk mengaktifkan chat.</div>
        <button id="llm-download" type="button" style="margin-top:10px">Download Akal-1B (~769 MB)</button>
        <div id="llm-progress-wrap" style="display:none">
          <div class="pbar"><div id="llm-pbar" class="pbar-fill"></div></div>
          <div class="hint" id="llm-progress"></div>
        </div>
        <div class="hint" style="margin-top:8px">
          <button id="llm-recheck" class="linkbtn" type="button" style="margin-top:0">Cek Ulang Status LLM</button>
        </div>
      </div>

      <div id="chat-log" class="chat-log"></div>
      <button id="chat-clear" class="linkbtn" type="button">Bersihkan Percakapan</button>

      <label for="chat-in">Pesan ke Akal-1B</label>
      <textarea id="chat-in" rows="2" placeholder="Tulis pertanyaan... (Ctrl+Enter untuk kirim)"></textarea>

      <div class="row" style="margin-top:4px">
        <div>
          <label for="chat-voice">Suara untuk jawaban chat</label>
          <select id="chat-voice">
            <option value="id">Indonesian Default (id)</option>
          </select>
        </div>
        <div>
          <label for="chat-ref">Opsional: Sampel audio 5–10 dtk untuk voice cloning (.wav/.ogg/.mp3)</label>
          <input id="chat-ref" type="file" accept="audio/*">
        </div>
      </div>
      <div class="row" style="align-items:end">
        <div>
          <label for="chat-voice-name">Simpan sampel sebagai profil suara (opsional)</label>
          <input id="chat-voice-name" type="text" placeholder="nama_profil">
        </div>
        <div>
          <button id="chat-save-voice" class="linkbtn" type="button" style="margin-top:0;width:100%">Simpan Profil Suara</button>
        </div>
      </div>
      <div class="hint" id="chat-voice-hint">Kosongkan sampel untuk memakai suara default/preset. Profil tersimpan otomatis muncul di daftar suara.</div>

      <label style="display:flex;align-items:center;gap:8px;margin-top:12px;font-weight:600;font-size:14px">
        <input type="checkbox" id="chat-speak" checked style="width:auto"> Bacakan jawaban dengan suara (pakai suara &amp; temperature di panel ini / panel atas)
      </label>
      <button id="chat-send" type="button">Kirim &amp; Jawab</button>
      <div class="hint" id="chat-hint">LLM: llama.cpp (OpenAI-compatible) atau Ollama lokal</div>
    </div>
  </div>
  <script>
    function insertSSML(kind) {
      const el = document.getElementById("text");
      if (kind === "sample") {
        el.value = '<speak>Assalamualaikum. <break time="600ms"/> <prosody rate="0.85" volume="+15%">Kode verifikasi Anda adalah</prosody> <say-as interpret-as="digits">407</say-as>.</speak>';
        return;
      }
      const snippets = {
        break: ' <break time="600ms"/> ',
        prosody: '<prosody rate="0.85" volume="+15%">teks pelan dan tegas</prosody>',
        digits: '<say-as interpret-as="digits">407</say-as>',
        ar: '<lang xml:lang="ar">بسم الله</lang>',
        whisper: '[whisper]rahasia sebentar ya[/whisper]',
        excited: '[excited]Alhamdulillah berhasil![/excited]',
        calm: '[calm]Tenang, mari kita bahas pelan-pelan.[/calm]',
        laugh: ' [laugh] '
      };
      const add = snippets[kind] || "";
      const start = el.selectionStart || el.value.length;
      const end = el.selectionEnd || el.value.length;
      el.value = el.value.slice(0, start) + add + el.value.slice(end);
      el.focus();
    }

    const tempEl = document.getElementById("temp");
    const tempVal = document.getElementById("temp-val");
    tempEl.addEventListener("input", () => { tempVal.textContent = tempEl.value; });

    function fileToB64(file) {
      return file.arrayBuffer().then(buf => {
        const bytes = new Uint8Array(buf);
        let bin = "";
        for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
        return { ref_b64: btoa(bin), ref_name: file.name };
      });
    }

    async function refreshVoices() {
      let local = [];
      try {
        const d = await fetch("/api/voices").then(r => r.json());
        local = d.local_voices || [];
      } catch (e) {}
      for (const id of ["voice", "chat-voice"]) {
        const sel = document.getElementById(id);
        if (!sel) continue;
        const cur = sel.value;
        [...sel.querySelectorAll("option[data-local]")].forEach(o => o.remove());
        local.forEach(v => {
          const opt = document.createElement("option");
          opt.value = v; opt.textContent = "Profil Lokal: " + v; opt.setAttribute("data-local", "1");
          sel.appendChild(opt);
        });
        if (cur && [...sel.options].some(o => o.value === cur)) sel.value = cur;
      }
    }
    refreshVoices();

    document.getElementById("go").addEventListener("click", async () => {
      const btn = document.getElementById("go");
      const out = document.getElementById("out");
      const meta = document.getElementById("meta");
      const player = document.getElementById("player");
      btn.disabled = true; btn.textContent = "Sedang menyintesis suara...";

      let refB64 = null, refName = null;
      const file = document.getElementById("ref").files[0];
      if (file) {
        refName = file.name;
        const buf = await file.arrayBuffer();
        const bytes = new Uint8Array(buf);
        let bin = "";
        for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
        refB64 = btoa(bin);
      }

      try {
        const res = await fetch("/api/synthesize", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            text: document.getElementById("text").value,
            voice: document.getElementById("voice").value,
            temp: parseFloat(tempEl.value),
            ref_b64: refB64,
            ref_name: refName
          })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Gagal menyintesis");
        player.src = "data:audio/wav;base64," + data.wav_b64;
        meta.textContent = `Teks ternormalisasi: "${data.normalized_text}" · Durasi ${data.audio_sec}s dalam ${data.gen_sec}s (${data.rtf_x}x RT)`;
        out.style.display = "block";
        player.play().catch(() => {});
      } catch (e) {
        alert("Error: " + e.message);
      } finally {
        btn.disabled = false; btn.textContent = "Buat Suara Sekarang";
      }
    });
    // ===== Chat Akal-1B + TTS =====
    const chatLog = document.getElementById("chat-log");
    const chatIn = document.getElementById("chat-in");
    const chatSend = document.getElementById("chat-send");
    const chatSpeak = document.getElementById("chat-speak");
    let chatHistory = [];
    let yapping = false;

    // ===== Status & download Akal-1B =====
    const llmStatusEl = document.getElementById("llm-status");
    const llmInstallEl = document.getElementById("llm-install");
    const llmDownloadBtn = document.getElementById("llm-download");
    const llmMsgEl = document.getElementById("llm-install-msg");
    const llmPwrap = document.getElementById("llm-progress-wrap");
    const llmPbar = document.getElementById("llm-pbar");
    const llmPtxt = document.getElementById("llm-progress");
    let llmPollTimer = null;

    function mb(n) { return (n / 1048576).toFixed(1); }

    function renderLlmStatus(st) {
      const d = st.download || {};
      if (st.available) {
        llmStatusEl.textContent = "Akal-1B siap dipakai (" + st.backend + " · " + st.model + ")";
        llmStatusEl.className = "llm-status llm-ok";
        llmInstallEl.style.display = "none";
        chatSend.disabled = false;
        return;
      }
      llmStatusEl.textContent = "Akal-1B belum terpasang atau belum berjalan";
      llmStatusEl.className = "llm-status llm-bad";
      llmInstallEl.style.display = "block";
      chatSend.disabled = true;
      if (d.status === "downloading" || d.status === "finalizing") {
        llmDownloadBtn.disabled = true;
        llmDownloadBtn.textContent = "Sedang mengunduh...";
        llmPwrap.style.display = "block";
        const pct = d.total ? Math.min(100, d.downloaded / d.total * 100) : 0;
        llmPbar.style.width = pct.toFixed(1) + "%";
        llmPtxt.textContent = (d.phase || "Mengunduh model") + ": " + mb(d.downloaded) + " / " + (d.total ? mb(d.total) + " MB" : "? MB") + " (" + pct.toFixed(0) + "%)";
        llmMsgEl.textContent = "Mengunduh model Akal-1B... jangan tutup halaman ini.";
      } else if (d.status === "error") {
        llmDownloadBtn.disabled = false;
        llmDownloadBtn.textContent = "Coba Download Lagi";
        llmPwrap.style.display = "none";
        llmMsgEl.textContent = "Download gagal: " + (d.error || "kesalahan tidak diketahui");
      } else if (d.status === "downloaded") {
        llmDownloadBtn.disabled = false;
        llmDownloadBtn.textContent = "Pasang Ulang ke Ollama";
        llmPwrap.style.display = "block";
        llmPbar.style.width = "100%";
        llmPtxt.textContent = "Model sudah terunduh.";
        llmMsgEl.textContent = d.message || "Model sudah terunduh.";
      } else if (d.status === "done") {
        llmDownloadBtn.disabled = true;
        llmDownloadBtn.textContent = "Model Siap";
        llmMsgEl.textContent = d.message || "Model siap.";
      } else {
        llmDownloadBtn.disabled = false;
        llmDownloadBtn.textContent = "Download Akal-1B (~769 MB)";
        llmPwrap.style.display = "none";
        llmMsgEl.textContent = "Akal-1B belum terpasang atau belum berjalan. Unduh model resmi Akal-1B (~769 MB); jika Ollama terpasang, model langsung didaftarkan otomatis." + (st.detail ? " (" + st.detail + ")" : "");
      }
    }

    async function checkLlm() {
      try {
        const st = await fetch("/api/llm/status").then(r => r.json());
        renderLlmStatus(st);
        if (st.available && llmPollTimer) { clearInterval(llmPollTimer); llmPollTimer = null; }
        return st;
      } catch (e) {
        llmStatusEl.textContent = "Gagal memeriksa status LLM: " + e.message;
        llmStatusEl.className = "llm-status llm-bad";
        return null;
      }
    }

    async function pollLlm() {
      const st = await checkLlm();
      if (!st) return;
      const ds = (st.download || {}).status;
      if (st.available || ds === "error" || ds === "downloaded" || ds === "done" || ds === "idle") {
        if (llmPollTimer) { clearInterval(llmPollTimer); llmPollTimer = null; }
      }
    }

    llmDownloadBtn.addEventListener("click", async () => {
      llmDownloadBtn.disabled = true;
      llmDownloadBtn.textContent = "Menyiapkan...";
      try {
        await fetch("/api/llm/download", { method: "POST" });
      } catch (e) {}
      await checkLlm();
      if (!llmPollTimer) llmPollTimer = setInterval(pollLlm, 1500);
    });

    document.getElementById("llm-recheck").addEventListener("click", () => checkLlm());
    checkLlm();

    function addMsg(role, text) {
      const div = document.createElement("div");
      div.className = "msg " + (role === "error" ? "err" : role);
      div.textContent = text;
      chatLog.appendChild(div);
      chatLog.scrollTop = chatLog.scrollHeight;
      return div;
    }

    async function speakInto(div, text) {
      const plain = text.replace(/[*_`#>|]/g, " ").replace(/\s+/g, " ").trim();
      if (!plain) return;
      try {
        const payload = {
          text: plain,
          voice: document.getElementById("chat-voice").value,
          temp: parseFloat(tempEl.value)
        };
        const chatRef = document.getElementById("chat-ref").files[0];
        if (chatRef) {
          const r = await fileToB64(chatRef);
          payload.ref_b64 = r.ref_b64;
          payload.ref_name = r.ref_name;
        }
        const res = await fetch("/api/synthesize", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Gagal menyintesis");
        const audio = document.createElement("audio");
        audio.controls = true;
        audio.src = "data:audio/wav;base64," + data.wav_b64;
        div.appendChild(audio);
        audio.play().catch(() => {});
        chatLog.scrollTop = chatLog.scrollHeight;
      } catch (e) {
        addMsg("error", "TTS gagal: " + e.message);
      }
    }

    async function sendChat() {
      const text = chatIn.value.trim();
      if (!text || yapping) return;
      yapping = true;
      chatSend.disabled = true;
      chatSend.textContent = "Akal sedang berpikir...";
      addMsg("user", text);
      chatHistory.push({ role: "user", content: text });
      chatIn.value = "";
      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ messages: chatHistory })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Gagal menghubungi Akal LLM");
        const reply = data.reply || "(jawaban kosong)";
        chatHistory.push({ role: "assistant", content: reply });
        const div = addMsg("assistant", reply);
        const tps = data.timings && data.timings.predicted_per_second ? data.timings.predicted_per_second.toFixed(1) : "?";
        document.getElementById("chat-hint").textContent = "Jawaban terakhir: " + (data.usage && data.usage.completion_tokens ? data.usage.completion_tokens : "?") + " token · " + tps + " tok/s";
        if (chatSpeak.checked) await speakInto(div, reply);
      } catch (e) {
        addMsg("error", e.message);
      } finally {
        yapping = false;
        chatSend.disabled = false;
        chatSend.textContent = "Kirim & Jawab";
      }
    }

    document.getElementById("chat-save-voice").addEventListener("click", async () => {
      const btn = document.getElementById("chat-save-voice");
      const hint = document.getElementById("chat-voice-hint");
      const file = document.getElementById("chat-ref").files[0];
      const name = document.getElementById("chat-voice-name").value.trim();
      if (!file) { hint.textContent = "Pilih file sampel audio dulu."; return; }
      if (!name) { hint.textContent = "Isi nama profil dulu (huruf, angka, _ atau -)."; return; }
      btn.disabled = true; btn.textContent = "Menyimpan...";
      try {
        const r = await fileToB64(file);
        const res = await fetch("/api/save-voice", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: name, ref_b64: r.ref_b64, ref_name: r.ref_name })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Gagal menyimpan profil");
        await refreshVoices();
        document.getElementById("chat-voice").value = name;
        hint.textContent = "Profil suara '" + name + "' tersimpan dan dipilih untuk jawaban chat.";
      } catch (e) {
        hint.textContent = "Gagal: " + e.message;
      } finally {
        btn.disabled = false; btn.textContent = "Simpan Profil Suara";
      }
    });

    chatSend.addEventListener("click", sendChat);

    chatIn.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); sendChat(); }
    });
    document.getElementById("chat-clear").addEventListener("click", () => {
      chatHistory = [];
      chatLog.innerHTML = "";
      document.getElementById("chat-hint").textContent = "Percakapan dibersihkan.";
    });
  </script>
</body>
</html>
"""


class VoiceHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, obj: dict):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/voices":
            local = sorted(p.stem for p in VOICES_DIR.glob("*.npy")) if VOICES_DIR.is_dir() else []
            self._send_json(200, {"local_voices": local})
        elif self.path == "/api/llm/status":
            self._send_json(200, llm_status_payload())
        else:
            self.send_error(404)

    def _handle_chat(self):
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8-sig"))
        except Exception:
            self._send_json(400, {"error": "JSON tidak valid"})
            return
        history = payload.get("messages") or []
        if not history:
            self._send_json(400, {"error": "Pesan kosong"})
            return
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
        for m in history:
            role = m.get("role")
            content = str(m.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                msgs.append({"role": role, "content": content})
        llm = detect_llm()
        if not llm["available"]:
            self._send_json(503, {
                "error": "Akal-1B belum terpasang atau belum berjalan. Klik tombol Download Akal-1B di panel chat untuk mengunduh modelnya.",
                "need_install": True,
            })
            return
        body_obj = {
            "model": llm["model"],
            "messages": msgs,
            "max_tokens": int(payload.get("max_tokens") or 512),
            "temperature": float(payload.get("temperature") if payload.get("temperature") is not None else 0.6),
        }
        req = urllib.request.Request(
            llm["chat_url"],
            data=json.dumps(body_obj).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8-sig"))
            reply = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
        except Exception as e:
            self._send_json(502, {"error": "Gagal menghubungi Akal LLM (" + llm["backend"] + "): " + str(e)})
            return
        self._send_json(200, {"reply": (reply or "").strip(), "backend": llm["backend"], "timings": data.get("timings") or {}, "usage": data.get("usage") or {}})

    def _handle_save_voice(self):
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8-sig"))
        except Exception:
            self._send_json(400, {"error": "JSON tidak valid"})
            return
        name = (payload.get("name") or "").strip()
        if not name or not all(c.isalnum() or c in "-_" for c in name):
            self._send_json(400, {"error": "Nama profil hanya boleh huruf, angka, garis bawah, atau tanda hubung"})
            return
        if not payload.get("ref_b64"):
            self._send_json(400, {"error": "Sampel audio kosong"})
            return
        ext = Path(payload.get("ref_name") or "ref.wav").suffix or ".wav"
        tmp_ref = None
        try:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
                tf.write(base64.b64decode(payload["ref_b64"]))
                tmp_ref = tf.name
            eng = get_engine()
            _, saved = eng.encode_and_save_voice(tmp_ref, name=name)
            self._send_json(200, {"name": name, "saved": Path(saved).name if saved else None})
        except Exception as e:
            self._send_json(500, {"error": str(e)})
        finally:
            if tmp_ref and os.path.exists(tmp_ref):
                os.remove(tmp_ref)

    def _handle_llm_download(self):
        global _DL_THREAD
        with _DL_LOCK:
            busy = _DL["status"] in ("downloading", "finalizing")
            if not busy and (_DL_THREAD is None or not _DL_THREAD.is_alive()):
                _DL.update({"status": "downloading", "phase": "Menyiapkan unduhan...", "downloaded": 0, "total": 0, "message": "", "error": ""})
                _DL_THREAD = threading.Thread(target=_llm_download_worker, daemon=True)
                _DL_THREAD.start()
        self._send_json(200, llm_status_payload())

    def do_POST(self):
        if self.path == "/api/chat":
            self._handle_chat()
            return
        if self.path == "/api/llm/download":
            self._handle_llm_download()
            return
        if self.path == "/api/save-voice":
            self._handle_save_voice()
            return
        if self.path != "/api/synthesize":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8-sig"))
        text = (payload.get("text") or "").strip()
        if not text:
            self._send_json(400, {"error": "Teks tidak boleh kosong"})
            return

        voice = payload.get("voice") or "id"
        temp = float(payload.get("temp") or 0.65)
        tmp_ref = None
        try:
            if payload.get("ref_b64"):
                ext = Path(payload.get("ref_name") or "ref.wav").suffix or ".wav"
                with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
                    tf.write(base64.b64decode(payload["ref_b64"]))
                    tmp_ref = tf.name
                voice = tmp_ref

            eng = get_engine()
            res = eng.synthesize(text, lang="id", voice=voice, temp=temp)
            buf = io.BytesIO()
            sf.write(buf, res["wav"], res["sample_rate"], format="WAV")
            self._send_json(200, {
                "normalized_text": res["normalized_text"],
                "audio_sec": res["audio_sec"],
                "gen_sec": res["gen_sec"],
                "rtf_x": res["rtf_x"],
                "wav_b64": base64.b64encode(buf.getvalue()).decode("ascii"),
            })
        except Exception as e:
            self._send_json(500, {"error": str(e)})
        finally:
            if tmp_ref and os.path.exists(tmp_ref):
                os.remove(tmp_ref)


def main():
    print(f"[Akal-Voice-Web] Studio aktif di http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), VoiceHandler).serve_forever()


if __name__ == "__main__":
    main()
