#!/usr/bin/env python3
"""
Hakikat Dergisi -> Gerçek İnsan Sesinde MP3 Dönüştürücü (Microsoft Neural TTS / edge-tts)
Kullanım:
  python mp3_uret.py --issues 399,398 --voice tr-TR-AhmetNeural --data-dir data --out-dir mp3_out
  python mp3_uret.py --latest 1 --data-dir site/data --out-dir mp3_out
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

try:
    import edge_tts
except ImportError:
    print("edge-tts kurulu değil. Kurmak için: pip install edge-tts", file=sys.stderr)
    sys.exit(1)

PAGES_BASE = "https://sametegeli-oss.github.io/HakikatDergi"


def html_to_speech_text(title, issue_no, date_str, body_html):
    text = re.sub(r"(?:</(?:p|div|h[1-6]|li|blockquote)>|<br\s*/?>)+", "\n", body_html or "", flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = htmllib.unescape(text).replace("\u00ad", "")
    # Doğal Türkçe telaffuz filtresi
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


def load_issue_json(no, data_dir):
    local_p = os.path.join(data_dir, "issues", f"{no}.json")
    if os.path.isfile(local_p):
        with open(local_p, "r", encoding="utf-8") as f:
            return json.load(f)
    url = f"{PAGES_BASE}/data/issues/{no}.json"
    with urllib.request.urlopen(url, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


async def synth_one(text, out_path, voice, rate):
    for attempt in range(3):
        try:
            comm = edge_tts.Communicate(text, voice=voice, rate=rate)
            await comm.save(out_path)
            if os.path.isfile(out_path) and os.path.getsize(out_path) > 500:
                return os.path.getsize(out_path)
        except Exception as e:
            if attempt == 2:
                raise e
            await asyncio.sleep(2 * (attempt + 1))
    raise RuntimeError("MP3 oluşturulamadı")


async def process_issue(no, data_dir, out_dir, voice, rate, repo):
    issue = load_issue_json(no, data_dir)
    iss_out = os.path.join(out_dir, str(no))
    os.makedirs(iss_out, exist_ok=True)
    date_str = ",".join((issue.get("title") or "").split(",")[1:]).strip()
    articles = issue.get("articles") or []
    manifest_tracks = []
    sem = asyncio.Semaphore(2)

    async def run_art(idx, art):
        fname = f"hakikat-{no}-{idx + 1:02d}.mp3"
        fpath = os.path.join(iss_out, fname)
        speech = html_to_speech_text(art.get("title", ""), no, date_str, art.get("html", ""))
        async with sem:
            sz = await synth_one(speech, fpath, voice, rate)
        print(f"  ✓ {fname} ({sz // 1024} KB) — {art.get('title', '')[:50]}")
        url = f"https://github.com/{repo}/releases/download/audio-{no}/{fname}"
        return {
            "idx": idx,
            "id": art.get("id", ""),
            "title": art.get("title", ""),
            "file": fname,
            "size": sz,
            "url": url,
            "voice": voice,
        }

    results = await asyncio.gather(*(run_art(i, a) for i, a in enumerate(articles)))
    manifest_tracks = sorted(results, key=lambda x: x["idx"])
    meta = {
        "no": no,
        "title": issue.get("title", f"{no}.SAYI"),
        "voice": voice,
        "generatedAt": int(time.time() * 1000),
        "tracks": manifest_tracks,
    }
    with open(os.path.join(iss_out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, separators=(",", ":"))
    return meta


async def main_async():
    ap = argparse.ArgumentParser()
    ap.add_argument("--issues", default="", help="Virgülle ayrılmış sayı numaraları (ör. 399,398)")
    ap.add_argument("--latest", type=int, default=0, help="En yeni N sayıyı çevir")
    ap.add_argument("--voice", default="tr-TR-AhmetNeural", help="tr-TR-AhmetNeural veya tr-TR-EmelNeural")
    ap.add_argument("--rate", default="+0%", help="Konuşma hızı (ör. +0%, +10%, -5%)")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="mp3_out")
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "sametegeli-oss/HakikatDergi"))
    args = ap.parse_args()

    nos = []
    if args.issues.strip():
        nos = [int(x.strip()) for x in args.issues.split(",") if x.strip().isdigit()]
    if args.latest > 0:
        list_p = os.path.join(args.data_dir, "list.json")
        if os.path.isfile(list_p):
            with open(list_p, "r", encoding="utf-8") as f:
                items = json.load(f)
        else:
            with urllib.request.urlopen(f"{PAGES_BASE}/data/list.json", timeout=20) as r:
                items = json.loads(r.read().decode("utf-8"))
        for it in items[:args.latest]:
            if it["no"] not in nos:
                nos.append(it["no"])

    if not nos:
        print("Dönüştürülecek sayı belirtilmedi (--issues veya --latest).")
        return

    os.makedirs(args.out_dir, exist_ok=True)
    for no in nos:
        print(f"=== {no}. Sayı MP3 oluşturuluyor ({args.voice}) ===")
        await process_issue(no, args.data_dir, args.out_dir, args.voice, args.rate, args.repo)


if __name__ == "__main__":
    asyncio.run(main_async())
