#!/usr/bin/env python3
"""
Hakikat Dergisi -> Hızlı, Parçalı, Kelime Zamanlamalı (WordBoundary) MP3 Dönüştürücü
1. Microsoft Neural TTS (edge-tts): MP3 + her kelimenin milisaniye zamanlamasını (timings JSON) üretir.
2. Yerel çevrimdışı yedek (Piper DFKI): edge-tts erişilemezse 4 çekirdekte hızlı MP3 üretir.
"""
import argparse
import asyncio
import concurrent.futures
import glob
import html as htmllib
import inspect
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


def html_to_speech_text(title, issue_no, date_str, body_html):
    text = re.sub(r"(?:</(?:p|div|h[1-6]|li|blockquote)>|<br\s*/?>)+", "\n", body_html or "", flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = htmllib.unescape(text).replace("\u00ad", "")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u200b-\u200f\ufeff]", "", text)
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


def mp3_duration_ms(mp3_bytes, fallback_ms=0):
    """ffprobe ile MP3 parçasının tam milisaniye süresini ölçer (parçalar arası kayma olmaz)."""
    if not shutil.which("ffprobe"):
        return fallback_ms
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
        tf.write(mp3_bytes)
        p = tf.name
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15
        )
        val = r.stdout.decode("utf-8", "replace").strip()
        return int(round(float(val) * 1000)) if val else fallback_ms
    except Exception:
        return fallback_ms
    finally:
        if os.path.exists(p):
            os.remove(p)


async def _edge_chunk(ch, voice, rate):
    import edge_tts
    sig = inspect.signature(edge_tts.Communicate.__init__)
    kw = {"voice": voice, "rate": rate}
    if "boundary" in sig.parameters:
        kw["boundary"] = "WordBoundary"
    comm = edge_tts.Communicate(ch, **kw)
    buf = bytearray()
    words = []
    last_end = 0
    async for msg in comm.stream():
        mtype = msg.get("type")
        if mtype == "audio":
            buf.extend(msg["data"])
        elif mtype == "WordBoundary":
            off_ms = int(msg.get("offset", 0) // 10000)
            dur_ms = int(msg.get("duration", 0) // 10000)
            w = (msg.get("text") or "").strip()
            if w:
                words.append([off_ms, w])
            last_end = max(last_end, off_ms + dur_ms)
        elif mtype == "SentenceBoundary" and not words:
            # Sadece cümle sınırı gelirse kelimelere orantılı dağıt
            off_ms = int(msg.get("offset", 0) // 10000)
            dur_ms = max(100, int(msg.get("duration", 0) // 10000))
            stxt = (msg.get("text") or "").strip()
            toks = [x for x in stxt.split() if x]
            tot = sum(len(x) + 1 for x in toks) or 1
            acc = 0
            for x in toks:
                words.append([off_ms + int(dur_ms * acc / tot), x])
                acc += len(x) + 1
            last_end = max(last_end, off_ms + dur_ms)
    if len(buf) < 100:
        raise RuntimeError("Boş ses")
    data = bytes(buf)
    dur = mp3_duration_ms(data, last_end + 150)
    return data, words, dur


async def probe_edge(voice):
    try:
        data, words, _ = await asyncio.wait_for(_edge_chunk("Bismillahirrahmanirrahim.", voice, "+0%"), timeout=12)
        print(f"edge-tts hazır (WordBoundary sayısı: {len(words)})", flush=True)
        return len(data) > 200
    except Exception as e:
        print(f"edge-tts erişilemedi ({e}) -> Yerel Piper Neural kullanılacak.", flush=True)
        return False


async def synth_edge_parallel(text, out_path, voice, rate):
    chunks = split_chunks(text, 3000)
    sem = asyncio.Semaphore(2)

    async def do_ch(idx, ch):
        async with sem:
            for att in range(4):
                try:
                    data, words, dur = await asyncio.wait_for(_edge_chunk(ch, voice, rate), timeout=35)
                    await asyncio.sleep(0.25)
                    return idx, data, words, dur
                except Exception:
                    if att == 3:
                        raise
                    await asyncio.sleep(2.0 * (att + 1))

    parts = await asyncio.gather(*(do_ch(i, c) for i, c in enumerate(chunks)))
    parts.sort(key=lambda x: x[0])
    all_words = []
    cur_ms = 0
    with open(out_path, "wb") as out:
        for _, data, words, dur in parts:
            out.write(data)
            for off_ms, w in words:
                all_words.append([cur_ms + off_ms, w])
            cur_ms += dur
    return os.path.getsize(out_path), all_words


def _piper_chunk_to_mp3(args):
    idx, ch, model_path, tmp_dir = args
    piper_bin = shutil.which("piper")
    cmd = [piper_bin] if piper_bin else [sys.executable, "-m", "piper"]
    wav_p = os.path.join(tmp_dir, f"c_{idx:04d}.wav")
    mp3_p = os.path.join(tmp_dir, f"c_{idx:04d}.mp3")
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = "1"
    env["ORT_NUM_THREADS"] = "1"
    try:
        r1 = subprocess.run(
            cmd + ["--model", model_path, "--output_file", wav_p],
            input=ch.encode("utf-8"),
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            env=env, timeout=180
        )
        if r1.returncode != 0:
            raise RuntimeError("piper hata: " + r1.stderr.decode("utf-8", "replace")[:300])
        r2 = subprocess.run(
            ["ffmpeg", "-y", "-i", wav_p, "-codec:a", "libmp3lame", "-b:a", "64k", "-ar", "22050", "-ac", "1", mp3_p],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            timeout=90
        )
        if r2.returncode != 0:
            raise RuntimeError("ffmpeg hata: " + r2.stderr.decode("utf-8", "replace")[:300])
        return idx, mp3_p
    finally:
        if os.path.exists(wav_p):
            os.remove(wav_p)


def synth_piper_parallel(text, out_path, model_path, workers=4):
    chunks = split_chunks(text, 3500)
    tmp_dir = tempfile.mkdtemp(prefix="hk_mp3_")
    try:
        tasks = [(i, ch, model_path, tmp_dir) for i, ch in enumerate(chunks)]
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            for res in ex.map(_piper_chunk_to_mp3, tasks):
                results.append(res)
        results.sort(key=lambda x: x[0])
        if len(results) == 1:
            shutil.move(results[0][1], out_path)
        else:
            list_p = os.path.join(tmp_dir, "list.txt")
            with open(list_p, "w", encoding="utf-8") as lf:
                for _, mp in results:
                    lf.write(f"file '{mp}'\n")
            subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_p, "-c", "copy", out_path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=120, check=True
            )
        return os.path.getsize(out_path)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


async def process_issue(no, data_dir, out_dir, voice, rate, repo, piper_model, use_edge):
    t0 = time.time()
    issue = load_issue_json(no, data_dir)
    iss_out = os.path.join(out_dir, str(no))
    tim_out = os.path.join(out_dir, "timings")
    os.makedirs(iss_out, exist_ok=True)
    os.makedirs(tim_out, exist_ok=True)
    date_str = ",".join((issue.get("title") or "").split(",")[1:]).strip()
    articles = issue.get("articles") or []
    tracks = []
    workers = max(2, min(4, os.cpu_count() or 2))

    for idx, art in enumerate(articles):
        fname = f"hakikat-{no}-{idx + 1:02d}.mp3"
        tname = f"{no}-{idx + 1:02d}.json"
        fpath = os.path.join(iss_out, fname)
        tpath = os.path.join(tim_out, tname)
        speech = html_to_speech_text(art.get("title", ""), no, date_str, art.get("html", ""))
        used_voice = voice
        words = []
        at0 = time.time()
        try:
            if use_edge:
                try:
                    sz, words = await synth_edge_parallel(speech, fpath, voice, rate)
                except Exception as e:
                    print(f"    (bu yazıda edge-tts hata, Piper yedeği kullanıldı: {e})", flush=True)
                    sz = await asyncio.to_thread(synth_piper_parallel, speech, fpath, piper_model, workers)
                    used_voice = "Türkçe Neural (DFKI)"
            else:
                sz = await asyncio.to_thread(synth_piper_parallel, speech, fpath, piper_model, workers)
                used_voice = "Türkçe Neural (DFKI)"

            timings_rel = ""
            if words:
                with open(tpath, "w", encoding="utf-8") as tf:
                    json.dump(words, tf, ensure_ascii=False, separators=(",", ":"))
                timings_rel = f"data/timings/{tname}"

            print(f"  ✓ [{idx+1}/{len(articles)}] {fname} ({sz // 1024} KB, {len(words)} kelime, {time.time()-at0:.1f}s)", flush=True)
            url = f"https://github.com/{repo}/releases/download/audio-{no}/{fname}"
            tracks.append({
                "idx": idx, "id": art.get("id", ""), "title": art.get("title", ""),
                "file": fname, "size": sz, "url": url, "voice": used_voice,
                "timings": timings_rel,
            })
        except Exception as e:
            print(f"  ✗ [{idx+1}/{len(articles)}] {fname} atlandı: {e}", file=sys.stderr, flush=True)

    if not tracks:
        raise RuntimeError(f"{no}. sayı için hiç MP3 üretilemedi")

    meta = {
        "no": no,
        "title": issue.get("title", f"{no}.SAYI"),
        "voice": tracks[0]["voice"],
        "generatedAt": int(time.time() * 1000),
        "tracks": tracks,
    }
    with open(os.path.join(iss_out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, separators=(",", ":"))
    print(f"=== {no}. Sayı tamamlandı: {len(tracks)} MP3 ({time.time()-t0:.1f}s) ===", flush=True)
    return meta


async def main_async():
    ap = argparse.ArgumentParser()
    ap.add_argument("--issues", default="")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--backfill", type=int, default=1)
    ap.add_argument("--voice", default="tr-TR-AhmetNeural")
    ap.add_argument("--rate", default="+0%")
    ap.add_argument("--piper-model", default="")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="mp3_out")
    ap.add_argument("--gh-output", default="")
    ap.add_argument("--update-index", default="")
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "sametegeli-oss/HakikatDergi"))
    args = ap.parse_args()

    if args.update_index:
        idx = json.load(open(args.update_index, encoding="utf-8")) if os.path.isfile(args.update_index) else {}
        for mp in glob.glob(os.path.join(args.out_dir, "*", "meta.json")):
            m = json.load(open(mp, encoding="utf-8"))
            idx[str(m["no"])] = m
        os.makedirs(os.path.dirname(os.path.abspath(args.update_index)), exist_ok=True)
        with open(args.update_index, "w", encoding="utf-8") as f:
            json.dump(idx, f, ensure_ascii=False, separators=(",", ":"))
        print(f"audio.json güncellendi. Toplam MP3'lü sayı: {len(idx)}")
        return

    nos = [int(x.strip()) for x in args.issues.split(",") if x.strip().isdigit()]
    if not nos and args.auto:
        audio_p = os.path.join(args.data_dir, "audio.json")
        existing = json.load(open(audio_p, encoding="utf-8")) if os.path.isfile(audio_p) else {}
        lst = json.load(open(os.path.join(args.data_dir, "list.json"), encoding="utf-8"))
        # Önce zamanlaması eksik mevcut son sayıyı (ör. 399) tamamla, yoksa sıradaki eksik sayıyı seç
        for it in lst:
            if not it.get("ready"):
                continue
            key = str(it["no"])
            has_timings = key in existing and any(t.get("timings") for t in (existing[key].get("tracks") or []))
            if key not in existing or not has_timings:
                nos.append(it["no"])
                if len(nos) >= max(1, args.backfill):
                    break

    if not nos:
        print("Tüm hazır sayılar zaten zamanlamalı MP3 yapılmış.")
        return

    use_edge = await probe_edge(args.voice)
    print(f"Seçilen motor: {'Microsoft Neural (edge-tts)' if use_edge else 'Yerel Piper Neural (DFKI)'}", flush=True)

    os.makedirs(args.out_dir, exist_ok=True)
    done_nos = []
    for no in nos:
        print(f"=== {no}. Sayı MP3 + kelime zamanlaması başlatılıyor ===", flush=True)
        await process_issue(no, args.data_dir, args.out_dir, args.voice, args.rate, args.repo, args.piper_model, use_edge)
        done_nos.append(no)

    if args.gh_output and done_nos:
        with open(args.gh_output, "a", encoding="utf-8") as f:
            f.write("targets=" + ",".join(str(n) for n in done_nos) + "\n")


if __name__ == "__main__":
    asyncio.run(main_async())
