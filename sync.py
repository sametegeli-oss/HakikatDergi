#!/usr/bin/env python3
"""
Hakikat Dergisi statik JSON senkronizasyonu (GitHub Actions / GitHub Pages için).
Yalnızca Python standart kütüphanesi kullanır.
Kullanım: python sync.py <cikti_klasoru> [--limit N] [--budget SANIYE]
"""
import concurrent.futures
import html as htmllib
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser

SITE = "https://www.hakikat.com"
LIST_URL = SITE + "/hakikat-dergisi"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 HakikatOkuyucu/2.0",
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9",
}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
SKIP_TAGS = {"script", "style", "iframe", "object", "embed", "form", "input", "button", "select", "textarea", "link", "meta", "noscript"}


def clean_text(s):
    if not s:
        return ""
    s = htmllib.unescape(s).replace("\u00ad", "")
    return re.sub(r"\s+", " ", s).strip()


def abs_url(u):
    if not u:
        return ""
    return urllib.parse.urljoin(SITE + "/", u.strip())


def fetch_html(url, retries=3):
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=25) as r:
                raw = r.read()
                return raw.decode("utf-8", errors="replace")
        except Exception as e:
            last_err = e
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
    raise last_err


class ClassBlockExtractor(HTMLParser):
    """Belirli CSS sınıflarına sahip öğelerin iç HTML ve düz metnini güvenli biçimde ayıklar."""
    def __init__(self, target_classes):
        super().__init__(convert_charrefs=False)
        self.targets = set(target_classes)
        self.results = {}
        self.stack = []  # aktif yakalanan hedefler: {cls, depth, parts, skip_depth}

    def _classes(self, attrs):
        for k, v in attrs:
            if k == "class" and v:
                return set(v.split())
        return set()

    def _clean_tag(self, tag, attrs, self_closing=False):
        kept = []
        for k, v in attrs:
            kl = k.lower()
            if kl == "style" and v:
                m = re.search(r"text-align\s*:\s*(left|right|center|justify)", v, re.I)
                if m:
                    kept.append(f'style="text-align:{m.group(1).lower()}"')
            elif kl in ("src", "href", "alt", "colspan", "rowspan") and v is not None:
                val = htmllib.unescape(v).strip()
                if kl == "src":
                    if not val:
                        continue
                    val = abs_url(val)
                elif kl == "href":
                    if re.match(r"^\s*javascript:", val, re.I):
                        continue
                    val = abs_url(val)
                kept.append(f'{kl}="{htmllib.escape(val, quote=True)}"')
        if tag == "img":
            kept.append('loading="lazy"')
        elif tag == "a" and any(a.startswith("href=") for a in kept):
            kept.append('target="_blank" rel="noopener"')
        attr_str = (" " + " ".join(kept)) if kept else ""
        return f"<{tag}{attr_str}>"

    def handle_starttag(self, tag, attrs):
        tl = tag.lower()
        classes = self._classes(attrs)
        # Mevcut yakalamalara yaz
        for st in self.stack:
            if st["skip_depth"] > 0:
                if tl not in VOID_TAGS:
                    st["skip_depth"] += 1
            elif tl in SKIP_TAGS or any("addthis" in c.lower() for c in classes):
                if tl not in VOID_TAGS:
                    st["skip_depth"] = 1
            else:
                st["parts"].append(self._clean_tag(tl, attrs))
            if tl not in VOID_TAGS:
                st["depth"] += 1

        # Yeni hedef başlat
        matched = (classes & self.targets) - set(self.results.keys())
        for cls in matched:
            if not any(s["cls"] == cls for s in self.stack):
                self.stack.append({"cls": cls, "depth": 1, "parts": [], "skip_depth": 0})

    def handle_startendtag(self, tag, attrs):
        tl = tag.lower()
        for st in self.stack:
            if st["skip_depth"] == 0 and tl not in SKIP_TAGS:
                st["parts"].append(self._clean_tag(tl, attrs, True))

    def handle_endtag(self, tag):
        tl = tag.lower()
        if tl in VOID_TAGS:
            return
        finished = []
        for st in self.stack:
            st["depth"] -= 1
            if st["depth"] <= 0:
                finished.append(st)
            elif st["skip_depth"] > 0:
                st["skip_depth"] -= 1
            else:
                st["parts"].append(f"</{tl}>")
        for st in finished:
            self.stack.remove(st)
            html_out = "".join(st["parts"]).strip()
            html_out = re.sub(r"(<p>(\s|&nbsp;|\u00a0)*</p>\s*){2,}", "<p>&nbsp;</p>", html_out)
            self.results[st["cls"]] = html_out

    def handle_data(self, data):
        for st in self.stack:
            if st["skip_depth"] == 0:
                st["parts"].append(htmllib.escape(data))

    def handle_entityref(self, name):
        for st in self.stack:
            if st["skip_depth"] == 0:
                st["parts"].append(f"&{name};")

    def handle_charref(self, name):
        for st in self.stack:
            if st["skip_depth"] == 0:
                st["parts"].append(f"&#{name};")


def strip_tags(h):
    return clean_text(re.sub(r"<[^>]+>", " ", h or ""))


def parse_list(html_str):
    issues = {}
    for m in re.finditer(r'<option\s+value="(/hakikat-dergisi/(\d+)-sayi)"[^>]*>([^<]+)</option>', html_str, re.I):
        path, no, title = m.group(1), int(m.group(2)), clean_text(m.group(3))
        issues[no] = {"no": no, "path": path, "title": title, "cover": ""}
    for m in re.finditer(r'href="(/hakikat-dergisi/(\d+)-sayi)"', html_str, re.I):
        path, no = m.group(1), int(m.group(2))
        if no not in issues:
            issues[no] = {"no": no, "path": path, "title": f"{no}.SAYI", "cover": ""}
    for m in re.finditer(r'(?:src|data-src)="([^"]*hakikat-dergisi-(\d+)-kapak[^"]*)"', html_str, re.I):
        src, no = m.group(1).split("?")[0], int(m.group(2))
        if no in issues and not issues[no]["cover"]:
            issues[no]["cover"] = abs_url(src)
    return sorted(issues.values(), key=lambda x: x["no"], reverse=True)


def slug_title(path):
    s = path.rstrip("/").split("/")[-1]
    s = re.sub(r"-\d+$", "", s).replace("-", " ").strip()
    return (s[0].upper() + s[1:]) if s else "Yazı"


def date_of(title):
    parts = (title or "").split(",")
    return ",".join(parts[1:]).strip() if len(parts) > 1 else ""


def sync_issue(item):
    no = item["no"]
    html_str = fetch_html(SITE + item["path"])
    ex = ClassBlockExtractor(["DergiDetay-Img", "DergiDetay-Title", "DergiDetay-Text"])
    ex.feed(html_str)

    cover = item.get("cover", "")
    img_m = re.search(r'src="([^"]+)"', ex.results.get("DergiDetay-Img", ""), re.I)
    if img_m:
        cover = abs_url(htmllib.unescape(img_m.group(1)).split("?")[0])

    intro_title = strip_tags(ex.results.get("DergiDetay-Title", ""))
    intro_html = ex.results.get("DergiDetay-Text", "")

    links = []
    seen = set()
    for m in re.finditer(rf'href="((?:https?://[^"]+)?/hakikat-dergisi/{no}/[^"#?]+)"', html_str, re.I):
        p = re.sub(r"^https?://[^/]+", "", m.group(1))
        if p not in seen:
            seen.add(p)
            links.append(p)

    toc = []
    articles = []
    if intro_html and len(strip_tags(intro_html)) > 20:
        aid = f"{no}/_sunus"
        articles.append({
            "id": aid, "no": no, "title": "Sunuş",
            "subtitle": intro_title or item["title"], "text": "",
            "date": date_of(item["title"]), "html": intro_html,
        })
        toc.append({"id": aid, "title": "Sunuş", "sub": intro_title})

    def fetch_art(path):
        ah = fetch_html(SITE + path)
        aex = ClassBlockExtractor([
            "DergiDetayOkuma-Top-Title", "DergiDetayOkuma-Top-Text",
            "DergiDetayOkuma-Top-SubTitle", "DergiDetayOkuma-Top-Tarih",
            "EserleriDetayOkumaContent",
        ])
        aex.feed(ah)
        title = strip_tags(aex.results.get("DergiDetayOkuma-Top-Title", "")) or slug_title(path)
        subtitle = strip_tags(aex.results.get("DergiDetayOkuma-Top-SubTitle", ""))
        text = strip_tags(aex.results.get("DergiDetayOkuma-Top-Text", ""))
        date = strip_tags(aex.results.get("DergiDetayOkuma-Top-Tarih", "")) or date_of(item["title"])
        body_html = aex.results.get("EserleriDetayOkumaContent", "")
        aid = path.replace("/hakikat-dergisi/", "", 1)
        return (
            {"id": aid, "title": title, "sub": subtitle},
            {"id": aid, "no": no, "title": title, "subtitle": subtitle, "text": text, "date": date, "html": body_html},
        )

    if links:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for t_entry, art in pool.map(fetch_art, links):
                toc.append(t_entry)
                articles.append(art)

    if not articles:
        raise RuntimeError(f"{no}. sayı içeriği bulunamadı")

    return {
        "no": no,
        "title": item["title"],
        "path": item["path"],
        "cover": cover,
        "toc": toc,
        "articles": articles,
        "syncedAt": int(time.time() * 1000),
    }


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "data"
    limit = int(os.environ.get("SYNC_LIMIT", "0"))
    budget = int(os.environ.get("SYNC_BUDGET", "900"))
    for i, a in enumerate(sys.argv):
        if a == "--limit" and i + 1 < len(sys.argv):
            limit = int(sys.argv[i + 1])
        elif a == "--budget" and i + 1 < len(sys.argv):
            budget = int(sys.argv[i + 1])

    issues_dir = os.path.join(out_dir, "issues")
    os.makedirs(issues_dir, exist_ok=True)

    print("Sayı listesi alınıyor...")
    items = parse_list(fetch_html(LIST_URL))
    print(f"Toplam {len(items)} sayı bulundu (en yeni: {items[0]['no'] if items else '-'}).")

    t0 = time.time()
    todo = [it for it in items if not os.path.isfile(os.path.join(issues_dir, f"{it['no']}.json"))]
    if limit > 0:
        todo = todo[:limit]
    print(f"İndirilecek yeni/eksik sayı: {len(todo)}")

    ok, fail = 0, 0
    def worker(it):
        if budget > 0 and (time.time() - t0) > budget:
            return None
        data = sync_issue(it)
        if data.get("cover") and not it.get("cover"):
            it["cover"] = data["cover"]
        target = os.path.join(issues_dir, f"{it['no']}.json")
        with open(target, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        return (it["no"], len(data["articles"]))

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ipool:
        futs = {ipool.submit(worker, it): it for it in todo}
        for fut in concurrent.futures.as_completed(futs):
            it = futs[fut]
            try:
                res = fut.result()
                if res is None:
                    continue
                ok += 1
                print(f"  ✓ {res[0]}. sayı ({res[1]} yazı)")
            except Exception as e:
                fail += 1
                print(f"  ✗ {it['no']}. sayı hata: {e}", file=sys.stderr)

    # list.json'a hangi sayıların hazır olduğunu ve eksik kapak görsellerini ekle
    for it in items:
        ip = os.path.join(issues_dir, f"{it['no']}.json")
        it["ready"] = os.path.isfile(ip)
        if it["ready"] and not it.get("cover"):
            try:
                with open(ip, "r", encoding="utf-8") as jf:
                    c = json.load(jf).get("cover")
                    if c:
                        it["cover"] = c
            except Exception:
                pass
    with open(os.path.join(out_dir, "list.json"), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, separators=(",", ":"))

    print(f"Tamamlandı: {ok} indirildi, {fail} hata, süre: {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
