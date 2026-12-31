#!/usr/bin/env python3
"""
Hakikat Dergisi -> Gerçek İnsan Sesinde MP3 Dönüştürücü
1. Öncelik: Microsoft Neural TTS (edge-tts: tr-TR-AhmetNeural / tr-TR-EmelNeural) — zaman aşımı korumalı
2. Hızlı Yerel Neural Yedek: Piper TTS (tr_TR-fahrettin-medium ONNX -> ffmpeg 64k MP3, %100 çevrimdışı)
3. Son Yedek: Google TTS (gTTS Türkçe)
"""
import argparse
import asyncio
import html as htmllib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

PAGES_BASE = "https://sametegeli-oss.github.io/HakikatDergi"
EDGE_DISABLED = False


def html_to_speech_text(title, issue_no, date_str, body_html):
    text = re.sub(r"(?:</(?:p|div|h[1-6]|li|blockquote)>|<br\s*/?>)+", "\n", body_html or "", flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = htmllib.unescape(text).replace("\u00ad", "")
    text = re.sub(
        r"[-–—]\s*(kuddise\s+sırruh|sallallahu\s+aleyhi\s+ve\s+sellem|radiyallahu\s+anh[aü]?m?|aleyhissel[âa]m|celle\s+cel[âa]l[üu]h[üu]?)\s*[-–—]",
        r", \1, ", text, flags=re.I
    )
    text = re.sub(r"\bs\.a\.v\.?", "sallallahu aleyhi ve sellem", text, flags=re.I)
    text = re.sub(r"\bk\.s\.?", "kuddise sırruh", text, flags=re.I)
    text = re.sub(r"\br\.a\.?", "radiyallahu anh", text, flags=re.I)
    text = re.sub(r"\br\.\s*anhüm\b", "radiyallahu anhüm", text, flags=re.I)
    text = re.sub(r"\bc\.c\.?", "celle celalühü", text, flags=re.I)
    text = re.sub(r"\bHz\.", "Hazreti", text)
    text = re.sub(r"\bA\.S\.?", "aleyhisselam", text)
    text = re.sub(
        r"\(([A-ZÇĞİÖŞÜa-zçğıöşüÂÎÛâîû'\s-]+?)\s*[:;]\s*(\d+(?:\s*[-–]\s*\d+)?)\)",
        r", \1 suresi \2. ayet.", text
    )
    text = re.sub(r"[•*▪▫►◄◆◇]", " ", text)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln and re.search(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9]", ln)]
    header = f"Hakikat Dergisi, {issue_no}. Sayı" + (f", {date_str}" if date_str else "") + f". {title}."
    return header + "\n\n" + "\n".join(lines)


def split_chunks(text, max_len=2800):
    if len(text) <= max_len:
        return [text]
    chunks, buf = [], ""
    for para in text.splitlines():
        para = para.strip()
        if not para:
            continue
        if len(para) > max_len:
            sents = re.findall(r"[^.!?…]+[.!?…]*\s*", para) or [para]
            for s in sents:
                if len(buf) + len(s) > max_len and buf:
                    chunks.append(buf.strip())
                    buf = s
                else:
                    buf += " " + s
        elif len(buf) + len(para) + 1 > max_len and buf:
            chunks.append(buf.strip())
            buf = para
        else:
            buf = (buf + "\n" + para).strip()
    if buf.strip():
        chunks.append(buf.strip())
    return chunks


def load_issue_json(no, data_dir):
    local_p = os.path.join(data_dir, "issues", f"{no}.json")
    if os.path.isfile(local_p):
        with open(local_p, "r", encoding="utf-8") as f:
            return json.load(f)
    url = f"{PAGES_BASE}/data/issues/{no}.json"
    with urllib.request.urlopen(url, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


async def _edge_chunk(ch, voice, rate):
    import edge_tts
    comm = edge_tts.Communicate(ch, voice=voice, rate=rate)
    buf = bytearray()
    async for msg in comm.stream():
        if msg["type"] == "audio":
            buf.extend(msg["data"])
    if len(buf) < 100:
        raise RuntimeError("Boş ses yanıtı")
    return bytes(buf)


async def synth_edge(text, out_path, voice, rate):
    chunks = split_chunks(text, 2800)
    with open(out_path, "wb") as out:
        for ch in chunks:
            data = await asyncio.wait_for(_edge_chunk(ch, voice, rate), timeout=25)
            out.write(data)
    return os.path.getsize(out_path)


def synth_piper(text, out_path, model_path):
    if not model_path or not os.path.isfile(model_path):
        raise RuntimeError("Piper modeli yok")
    piper_bin = shutil.which("piper")
    if not piper_bin:
        raise RuntimeError("piper komutu bulunamadı")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        wav_p = tf.name
    try:
        p = subprocess.run(
            [piper_bin, "--model", model_path, "--output_file", wav_p],
            input=text.encode("utf-8"),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=180, check=True
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", wav_p, "-codec:a", "libmp3lame", "-b:a", "64k", "-ac", "1", out_path],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=120, check=True
        )
        return os.path.getsize(out_path)
    finally:
        if os.path.exists(wav_p):
            os.remove(wav_p)


def synth_gtts(text, out_path):
    from gtts import gTTS
    chunks = split_chunks(text, 2000)
    with open(out_path, "wb") as out:
        for ch in chunks:
            tts = gTTS(text=ch, lang="tr", slow=False, timeout=20)
            tts.write_to_fp(out)
    return os.path.getsize(out_path)


async def synth_one(text, out_path, voice, rate, piper_model):
    global EDGE_DISABLED
    if not EDGE_DISABLED:
        try:
            sz = await synth_edge(text, out_path, voice, rate)
            if sz > 500:
                return sz, voice
        except Exception as e:
            EDGE_DISABLED = True
            print(f"    (edge-tts devre dışı bırakıldı, yerel neural sese geçiliyor: {e})", flush=True)
    if piper_model and os.path.isfile(piper_model):
        try:
            sz = await asyncio.to_thread(synth_piper, text, out_path, piper_model)
            if sz > 500:
                return sz, "Fahrettin Neural (Türkçe)"
        except Exception as e:
            print(f"    (piper hata, gTTS yedeğine geçiliyor: {e})", flush=True)
    sz = await asyncio.to_thread(synth_gtts, text, out_path)
    return sz, "Google Türkçe"


async def process_issue(no, data_dir, out_dir, voice, rate, repo, piper_model):
    issue = load_issue_json(no, data_dir)
    iss_out = os.path.join(out_dir, str(no))
    os.makedirs(iss_out, exist_ok=True)
    date_str = ",".join((issue.get("title") or "").split(",")[1:]).strip()
    articles = issue.get("articles") or []
    sem = asyncio.Semaphore(2)

    async def run_art(idx, art):
        fname = f"hakikat-{no}-{idx + 1:02d}.mp3"
        fpath = os.path.join(iss_out, fname)
        speech = html_to_speech_text(art.get("title", ""), no, date_str, art.get("html", ""))
        async with sem:
            sz, used_voice = await synth_one(speech, fpath, voice, rate, piper_model)
        print(f"  ✓ {fname} ({sz // 1024} KB, {used_voice}) — {art.get('title', '')[:45]}", flush=True)
        url = f"https://github.com/{repo}/releases/download/audio-{no}/{fname}"
        return {
            "idx": idx, "id": art.get("id", ""), "title": art.get("title", ""),
            "file": fname, "size": sz, "url": url, "voice": used_voice,
        }

    results = await asyncio.gather(*(run_art(i, a) for i, a in enumerate(articles)))
    manifest_tracks = sorted(results, key=lambda x: x["idx"])
    meta = {
        "no": no,
        "title": issue.get("title", f"{no}.SAYI"),
        "voice": manifest_tracks[0]["voice"] if manifest_tracks else voice,
        "generatedAt": int(time.time() * 1000),
        "tracks": manifest_tracks,
    }
    with open(os.path.join(iss_out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, separators=(",", ":"))
    return meta


async def main_async():
    ap = argparse.ArgumentParser()
    ap.add_argument("--issues", default="")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--voice", default="tr-TR-AhmetNeural")
    ap.add_argument("--rate", default="+0%")
    ap.add_argument("--piper-model", default="")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="mp3_out")
    ap.add_argument("--gh-output", default="")
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "sametegeli-oss/HakikatDergi"))
    args = ap.parse_args()

    nos = [int(x.strip()) for x in args.issues.split(",") if x.strip().isdigit()]
    if not nos and args.auto:
        audio_p = os.path.join(args.data_dir, "audio.json")
        existing = json.load(open(audio_p, encoding="utf-8")) if os.path.isfile(audio_p) else {}
        lst = json.load(open(os.path.join(args.data_dir, "list.json"), encoding="utf-8"))
        latest_no = lst[0]["no"]
        if str(latest_no) not in existing:
            nos = [latest_no]

    if not nos:
        print("Yeni MP3 gerektiren sayı yok.")
        return

    os.makedirs(args.out_dir, exist_ok=True)
    for no in nos:
        print(f"=== {no}. Sayı MP3 oluşturuluyor ({args.voice}) ===", flush=True)
        await process_issue(no, args.data_dir, args.out_dir, args.voice, args.rate, args.repo, args.piper_model)

    if args.gh_output:
        with open(args.gh_output, "a", encoding="utf-8") as f:
            f.write("targets=" + ",".join(str(n) for n in nos) + "\n")


if __name__ == "__main__":
    asyncio.run(main_async())
