#!/usr/bin/env python3
"""
Hakikat Dergisi -> Gerçek İnsan Sesinde MP3 Dönüştürücü
1. Öncelik: Microsoft Neural TTS (edge-tts: tr-TR-AhmetNeural / tr-TR-EmelNeural)
2. Otomatik Yedek: Google TTS (gTTS: Türkçe) — sunucu engeli olursa kesintisiz devam eder.
"""
import argparse
import asyncio
import html as htmllib
import json
import os
import re
import sys
import time
import urllib.request

PAGES_BASE = "https://sametegeli-oss.github.io/HakikatDergi"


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


def split_chunks(text, max_len=3200):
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


async def synth_edge(text, out_path, voice, rate):
    import edge_tts
    chunks = split_chunks(text, 3200)
    with open(out_path, "wb") as out:
        for ch in chunks:
            ok = False
            for attempt in range(2):
                try:
                    comm = edge_tts.Communicate(ch, voice=voice, rate=rate)
                    got = 0
                    async for msg in comm.stream():
                        if msg["type"] == "audio":
                            out.write(msg["data"])
                            got += len(msg["data"])
                    if got > 100:
                        ok = True
                        break
                except Exception:
                    await asyncio.sleep(1.5)
            if not ok:
                raise RuntimeError("edge-tts ses parçası alınamadı")
    return os.path.getsize(out_path)


def synth_gtts(text, out_path):
    from gtts import gTTS
    chunks = split_chunks(text, 2500)
    with open(out_path, "wb") as out:
        for ch in chunks:
            for attempt in range(3):
                try:
                    tts = gTTS(text=ch, lang="tr", slow=False)
                    tts.write_to_fp(out)
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(2 * (attempt + 1))
    return os.path.getsize(out_path)


async def synth_one(text, out_path, voice, rate):
    try:
        sz = await synth_edge(text, out_path, voice, rate)
        if sz > 500:
            return sz, voice
    except Exception as e:
        print(f"    (edge-tts yerine gTTS yedeğine geçiliyor: {e})", flush=True)
    sz = await asyncio.to_thread(synth_gtts, text, out_path)
    return sz, "Google Türkçe"


async def process_issue(no, data_dir, out_dir, voice, rate, repo):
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
            sz, used_voice = await synth_one(speech, fpath, voice, rate)
        print(f"  ✓ {fname} ({sz // 1024} KB, {used_voice}) — {art.get('title', '')[:45]}", flush=True)
        url = f"https://github.com/{repo}/releases/download/audio-{no}/{fname}"
        return {
            "idx": idx,
            "id": art.get("id", ""),
            "title": art.get("title", ""),
            "file": fname,
            "size": sz,
            "url": url,
            "voice": used_voice,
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
    ap.add_argument("--issues", default="", help="Virgülle ayrılmış sayı numaraları")
    ap.add_argument("--auto", action="store_true", help="Son sayı audio.json'da yoksa otomatik çevir")
    ap.add_argument("--voice", default="tr-TR-AhmetNeural")
    ap.add_argument("--rate", default="+0%")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="mp3_out")
    ap.add_argument("--gh-output", default="", help="GitHub Actions GITHUB_OUTPUT yolu")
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
        await process_issue(no, args.data_dir, args.out_dir, args.voice, args.rate, args.repo)

    if args.gh_output:
        with open(args.gh_output, "a", encoding="utf-8") as f:
            f.write("targets=" + ",".join(str(n) for n in nos) + "\n")


if __name__ == "__main__":
    asyncio.run(main_async())
