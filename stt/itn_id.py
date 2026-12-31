"""Indonesian & Islamic Inverse Text Normalizer (ITN) for Akal-STT-ID.

Converts raw spoken Indonesian STT transcripts into clean written Indonesian,
including currency (Rp), numbers, timezones (WIB/WITA/WIT), percentages,
temperatures, Quran/Hadith citations, and Islamic/UMKM phonetic spelling.
"""

from __future__ import annotations

import re

_ONES: dict[str, int] = {
    "nol": 0, "kosong": 0,
    "satu": 1, "se": 1, "esa": 1,
    "dua": 2, "tiga": 3, "empat": 4, "lima": 5,
    "enam": 6, "tujuh": 7, "delapan": 8, "sembilan": 9,
    "sepuluh": 10, "sebelas": 11,
}

_SCALES: dict[str, int] = {
    "puluh": 10,
    "belas": 10,
    "ratus": 100,
    "ribu": 1_000,
    "juta": 1_000_000,
    "miliar": 1_000_000_000,
    "milyar": 1_000_000_000,
    "triliun": 1_000_000_000_000,
}

_NUMBER_WORDS = set(_ONES.keys()) | set(_SCALES.keys()) | {
    "seratus", "seribu", "sejuta", "semiliar", "setriliun",
    "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan",
}

_PHONETIC_FIXES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(?:assalamu\s*alaikum|asalamualaikum|assalamualaikum)\b", re.I), "Assalamu'alaikum"),
    (re.compile(r"\b(?:wa\s*alaikum\s*salam|walaikumsalam)\b", re.I), "Wa'alaikumussalam"),
    (re.compile(r"\b(?:bismilah|bismillahirrahmanirrahim)\b", re.I), "Bismillah"),
    (re.compile(r"\b(?:alhamdulilah)\b", re.I), "Alhamdulillah"),
    (re.compile(r"\b(?:insya\s*allah|insaallah)\b", re.I), "Insya Allah"),
    (re.compile(r"\b(?:solat|salat|sholat)\b", re.I), "shalat"),
    (re.compile(r"\b(?:wudu|wudlu)\b", re.I), "wudhu"),
    (re.compile(r"\b(?:istimbat|istinbat)\b", re.I), "istinbath"),
    (re.compile(r"\b(?:fikh|fikih|fiqh)\b", re.I), "fiqih"),
    (re.compile(r"\bkuran\b", re.I), "quran"),
    (re.compile(r"\b(?:hadis\s+)?hr\.?\s*wajat\b", re.I), "HR."),
    (re.compile(r"\bsubhanahu\s+wa\s+ta'ala\b", re.I), "SWT"),
    (re.compile(r"\bs\.a\.w?\.?", re.I), "SAW"),
    (re.compile(r"\bwaktu\s+indonesia\s+barat\b", re.I), "WIB"),
    (re.compile(r"\bwaktu\s+indonesia\s+tengah\b", re.I), "WITA"),
    (re.compile(r"\bwaktu\s+indonesia\s+timur\b", re.I), "WIT"),
    (re.compile(r"\b(?:hadis|hadits)\s+riwayat\s+(?:buhori|bukhori|bukhari)\b", re.I), "HR. Bukhari"),
    (re.compile(r"\b(?:hadis|hadits)\s+riwayat\s+muslim\b", re.I), "HR. Muslim"),
    (re.compile(r"\b(?:hadis|hadits)\s+riwayat\s+(?:abu\s+daud|abu\s+dawud)\b", re.I), "HR. Abu Dawud"),
    (re.compile(r"\b(?:hadis|hadits)\s+riwayat\s+(?:tirmizi|tirmidzi|at\s+tirmidzi)\b", re.I), "HR. At-Tirmidzi"),
    (re.compile(r"\b(?:si\s+odi|ce\s+o\s+de|ceode)\b", re.I), "COD"),
    (re.compile(r"\b(?:kiu\s*ris|kiuris|qris)\b", re.I), "QRIS"),
    (re.compile(r"\b(?:al\s+bakoroh|al\s+baqoroh|al\s+baqarah)\b", re.I), "Al-Baqarah"),
    (re.compile(r"\b(?:al\s+fatihah|alfatihah)\b", re.I), "Al-Fatihah"),
    (re.compile(r"\b(?:ali\s+imron|ali\s+imran)\b", re.I), "Ali 'Imran"),
    (re.compile(r"\b(?:an\s+nisa|annisa)\b", re.I), "An-Nisa'"),
    (re.compile(r"\b(?:al\s+maidah|almaidah)\b", re.I), "Al-Ma'idah"),
    (re.compile(r"\b(?:al\s+ikhlas|alikhlas)\b", re.I), "Al-Ikhlas"),
]


def words_to_int(tokens: list[str]) -> int | None:
    """Parse Indonesian spoken number words into an integer."""
    if not tokens:
        return None
    total = 0
    current = 0
    matched_any = False

    for raw in tokens:
        w = raw.lower()
        if w == "seratus":
            current += 100
            matched_any = True
        elif w == "seribu":
            total += (current if current else 1) * 1_000
            current = 0
            matched_any = True
        elif w == "sejuta":
            total += (current if current else 1) * 1_000_000
            current = 0
            matched_any = True
        elif w == "semiliar":
            total += (current if current else 1) * 1_000_000_000
            current = 0
            matched_any = True
        elif w == "setriliun":
            total += (current if current else 1) * 1_000_000_000_000
            current = 0
            matched_any = True
        elif w in _ONES:
            current += _ONES[w]
            matched_any = True
        elif w == "belas":
            current = (current % 10) + 10 if current else 10
            matched_any = True
        elif w in ("puluh", "ratus"):
            mult = _SCALES[w]
            if current == 0:
                current = mult
            else:
                # Handle e.g. "dua ratus lima puluh" -> current=205 -> 200 + 5*10
                rem = current % 10
                head = current - rem
                current = head + (rem if rem else 1) * mult
            matched_any = True
        elif w in ("ribu", "juta", "miliar", "milyar", "triliun"):
            mult = _SCALES[w]
            total += (current if current else 1) * mult
            current = 0
            matched_any = True
        else:
            return None

    return (total + current) if matched_any else None


def _format_id_thousands(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _replace_number_phrases(text: str) -> str:
    """Replace contiguous Indonesian spoken number sequences when >= 2 words or paired with units."""
    words = text.split()
    out: list[str] = []
    i = 0
    while i < len(words):
        w_clean = re.sub(r"[.,!?;:]+$", "", words[i]).lower()
        prev_clean = re.sub(r"[.,!?;:]+$", "", words[i - 1]).lower() if i > 0 else ""
        if w_clean in _NUMBER_WORDS:
            if prev_clean in ("pukul", "jam") and w_clean in _ONES and i + 1 < len(words):
                nxt = re.sub(r"[.,!?;:]+$", "", words[i + 1]).lower()
                if nxt in _NUMBER_WORDS and nxt not in ("belas", "puluh"):
                    out.append(str(_ONES[w_clean]))
                    i += 1
                    continue
            j = i
            num_toks: list[str] = []
            last_punct = ""
            while j < len(words):
                wc = re.sub(r"[.,!?;:]+$", "", words[j]).lower()
                lp = words[j][len(re.sub(r"[.,!?;:]+$", "", words[j])):]
                if wc in _NUMBER_WORDS:
                    num_toks.append(wc)
                    last_punct = lp
                    j += 1
                    if lp:
                        break
                else:
                    break
            next_word = re.sub(r"[.,!?;:]+$", "", words[j]).lower() if j < len(words) else ""
            unit_follow = next_word in ("rupiah", "persen", "derajat", "wib", "wita", "wit", "ayat", "pcs", "buah", "orang", "hari")
            if len(num_toks) >= 2 or (len(num_toks) == 1 and unit_follow) or num_toks[0] in ("seratus", "seribu", "sejuta"):
                val = words_to_int(num_toks)
                if val is not None:
                    out.append(str(val) + last_punct)
                    i = j
                    continue
        out.append(words[i])
        i += 1
    return " ".join(out)


def normalize_stt_id(text: str) -> str:
    """Apply Indonesian + Islamic + UMKM Inverse Text Normalization to raw STT output."""
    if not text:
        return ""
    s = re.sub(r"\s+", " ", text.strip())

    # 1. Fix common Indonesian/Islamic/UMKM phonetic errors first
    for pat, repl in _PHONETIC_FIXES:
        s = pat.sub(repl, s)

    # 2. Convert spoken number phrases into digits
    s = _replace_number_phrases(s)

    # 3. Currency: "250000 rupiah" -> "Rp 250.000"
    def _rp_repl(m: re.Match[str]) -> str:
        raw_num = m.group(1).replace(".", "")
        return f"Rp {_format_id_thousands(int(raw_num))}"

    s = re.sub(r"\b(\d+(?:\.\d{3})*)\s+rupiah\b", _rp_repl, s, flags=re.I)

    # 4. Quran citation: "quran surat Al-Baqarah ayat 255" -> "QS. Al-Baqarah: 255"
    s = re.sub(
        r"\b(?:al[-\s]?)?(?:quran|qur'an)\s+(?:surat|surah)\s+([A-Za-z' \-]+?)\s+ayat\s+(\d+(?:\s*(?:sampai|-)\s*\d+)?)\b",
        lambda m: f"QS. {m.group(1).strip()}: {re.sub(r'\\s*sampai\\s*', '-', m.group(2).strip(), flags=re.I)}",
        s,
        flags=re.I,
    )

    # 5. Percentages & temperatures
    s = re.sub(r"\b(\d+)\s+persen\b", r"\1%", s, flags=re.I)
    s = re.sub(r"\b(\d+)\s+derajat\s+(?:celcius|celsius|selcius|selsius)\b", r"\1°C", s, flags=re.I)
    s = re.sub(r"\b(\d+)\s+derajat\s+fahrenheit\b", r"\1°F", s, flags=re.I)

    # 6. Time expressions: "pukul 8 30 wib" or "jam 15 00 wib" -> "08:30 WIB"
    def _time_repl(m: re.Match[str]) -> str:
        hh = int(m.group(1))
        mm = int(m.group(2) or 0)
        tz = m.group(3).upper()
        return f"{hh:02d}:{mm:02d} {tz}"

    s = re.sub(
        r"\b(?:pukul|jam)\s+(\d{1,2})(?:\s+(?:lewat\s+)?(\d{1,2})(?:\s+menit)?)?\s+(wib|wita|wit)\b",
        _time_repl,
        s,
        flags=re.I,
    )

    # 7. Capitalize first character cleanly
    if s:
        s = s[0].upper() + s[1:]
    return s
