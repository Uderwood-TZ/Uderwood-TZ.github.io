#!/usr/bin/env python3
"""Build or check a paper project page so search engines and AI agents can parse it.

  build   --config paper.json --out DIR   render assets/project_page/index.html (or --template),
                                          copy the PDF and logos next to it, and write
                                          CITATION.cff and bibtex.txt
  snippet --config paper.json             print only the <head> block (citation_* meta, Open
                                          Graph, JSON-LD) to paste into an existing page
  check   --page index.html [--arxiv ID]  report what an existing page is missing

Config fields: see assets/project_page/paper.example.json. Standard library only.
"""
import argparse, html, json, os, re, shutil, sys, urllib.parse, urllib.request
from html.parser import HTMLParser

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(SKILL, "assets", "project_page", "index.html")
esc = lambda s: html.escape(str(s or ""), quote=True)


def fetch(url, retries=4):
    """GET with backoff on rate limits; returns text or None."""
    import time, urllib.error
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "paper-geo"})
            return urllib.request.urlopen(req, timeout=40).read().decode()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and i < retries - 1:
                time.sleep(5 * (i + 1))
                continue
            return None
        except Exception:
            if i < retries - 1:
                time.sleep(3)
                continue
            return None


# ---------------------------------------------------------------- shared builders
def pdf_name(c):
    return os.path.basename(c["pdf"]) if c.get("pdf") else ""


def pdf_url(c):
    name = pdf_name(c)
    if not name:
        return ""
    base = c.get("page_url", "")
    return urllib.parse.urljoin(base if base.endswith("/") else base + "/", name) if base else name


def iso_date(d):
    return (d or "").replace("/", "-")


def citation_meta(c):
    tags = [("citation_title", c["title"])]
    tags += [("citation_author", a["name"]) for a in c["authors"]]
    tags.append(("citation_publication_date", c["publication_date"]))
    if c.get("conference_title"):
        tags.append(("citation_conference_title", c["conference_title"]))
    if c.get("arxiv_id"):
        tags.append(("citation_arxiv_id", c["arxiv_id"]))
    if pdf_url(c):
        tags.append(("citation_pdf_url", pdf_url(c)))
    return "\n".join(f'<meta name="{k}" content="{esc(v)}">' for k, v in tags)


def json_ld(c):
    same = [f"https://arxiv.org/abs/{c['arxiv_id']}"] if c.get("arxiv_id") else []
    same += [u for u in (c.get("links") or {}).values() if u and "<" not in u]
    d = {"@context": "https://schema.org", "@type": "ScholarlyArticle",
         "headline": c["title"], "name": c["title"],
         "author": [{"@type": "Person", "name": a["name"], **({"url": a["url"]} if a.get("url") else {})}
                    for a in c["authors"]],
         "datePublished": iso_date(c["publication_date"]), "abstract": c["abstract"],
         "keywords": ", ".join(c.get("keywords", [])), "sameAs": same}
    if c.get("page_url"):
        d["url"] = c["page_url"]
    if c.get("venue"):
        d["isPartOf"] = {"@type": "PublicationEvent", "name": c.get("conference_title") or c["venue"]}
    return json.dumps(d, ensure_ascii=False, indent=2)


def bibtex(c):
    if c.get("bibtex") and not c["bibtex"].lstrip().startswith("<"):
        return c["bibtex"].strip()
    year = re.search(r"\d{4}", c["publication_date"]).group(0)
    key = re.sub(r"\W", "", c["authors"][0]["name"].split()[-1].lower()) + year + re.sub(r"\W", "", c["short_name"].lower())
    fields = [("title", c["title"]), ("author", " and ".join(a["name"] for a in c["authors"])),
              ("booktitle" if c.get("conference_title") else "journal",
               c.get("conference_title") or f"arXiv preprint arXiv:{c.get('arxiv_id', '')}"),
              ("year", year)]
    if c.get("arxiv_id"):
        fields.append(("url", f"https://arxiv.org/abs/{c['arxiv_id']}"))
    kind = "inproceedings" if c.get("conference_title") else "article"
    return f"@{kind}{{{key},\n" + ",\n".join(f"  {k}={{{v}}}" for k, v in fields) + "\n}"


def citation_cff(c):
    def person(a):
        parts = a["name"].split()
        return f'  - family-names: "{parts[-1]}"\n    given-names: "{" ".join(parts[:-1])}"'
    year = re.search(r"\d{4}", c["publication_date"]).group(0)
    authors = "\n".join(person(a) for a in c["authors"])
    # preferred-citation makes GitHub's "Cite this repository" button export the paper, not @software
    nested = "\n".join("  " + l for l in authors.splitlines())
    lines = ["cff-version: 1.2.0",
             'message: "If you use this work, please cite the paper below."',
             f'title: "{c["short_name"]}"', "authors:", authors]
    code = (c.get("links") or {}).get("Code")
    if code and "<" not in code:
        lines.append(f'repository-code: "{code}"')
    if c.get("page_url") and "<" not in c["page_url"]:
        lines.append(f'url: "{c["page_url"]}"')
    lines += ["preferred-citation:",
             f'  type: {"conference-paper" if c.get("conference_title") else "article"}',
             f'  title: "{c["title"]}"', "  authors:", nested, f"  year: {year}"]
    if c.get("conference_title"):
        lines.append(f'  conference:\n    name: "{c["conference_title"]}"')
    if c.get("arxiv_id"):
        lines.append(f'  url: "https://arxiv.org/abs/{c["arxiv_id"]}"')
        lines.append(f'  identifiers:\n    - type: doi\n      value: "10.48550/arXiv.{c["arxiv_id"]}"')
    return "\n".join(lines) + "\n"


def og_image(c):
    """Social cards need an absolute image URL."""
    if not c.get("teaser"):
        return ""
    img = c["teaser"]["image"]
    if c.get("page_url") and not img.startswith("http"):
        base = c["page_url"] if c["page_url"].endswith("/") else c["page_url"] + "/"
        img = urllib.parse.urljoin(base, img)
    return f'<meta property="og:image" content="{esc(img)}">'


def head_snippet(c):
    og_img = og_image(c)
    return (f"<title>{esc(page_title(c))}</title>\n"
            f'<meta name="description" content="{esc(c["tldr"])}">\n'
            f"{citation_meta(c)}\n"
            f'<meta property="og:type" content="article">\n<meta property="og:title" content="{esc(c["title"])}">\n'
            f'<meta property="og:description" content="{esc(c["tldr"])}">\n{og_img}\n'
            + (f'<link rel="canonical" href="{esc(c["page_url"])}">\n' if c.get("page_url") else "")
            + f'<meta name="twitter:card" content="{"summary_large_image" if c.get("teaser") else "summary"}">\n'
            f'<script type="application/ld+json">\n{json_ld(c)}\n</script>')


def page_title(c):
    return f'{c["title"]} ({c["venue"]})' if c.get("venue") else c["title"]


# ---------------------------------------------------------------- build
def logos_html(c, out):
    """Copy logo images (config "logos": [{"src", "alt", "height"} or {"divider": true}]) next to
    the page and return the header markup. Lab templates use this; the default template ignores it."""
    parts = []
    for lg in c.get("logos") or []:
        if lg.get("divider"):
            parts.append('<span class="logo-divider"></span>')
            continue
        name = os.path.basename(lg["src"])
        os.makedirs(os.path.join(out, "logos"), exist_ok=True)
        if os.path.exists(lg["src"]):
            shutil.copy(lg["src"], os.path.join(out, "logos", name))
        parts.append(f'<img src="logos/{esc(name)}" alt="{esc(lg.get("alt", ""))}" '
                     f'style="height:{esc(lg.get("height", "40px"))}">')
    return "".join(parts)


def build(c, out, template=TEMPLATE):
    for f in ("title", "short_name", "authors", "publication_date", "abstract", "tldr"):
        if not c.get(f):
            sys.exit(f"配置缺少字段：{f}")
    if not re.fullmatch(r"\d{4}/\d{2}/\d{2}", c["publication_date"]):
        sys.exit("publication_date 必须是 YYYY/MM/DD（Google Scholar 的要求）")
    os.makedirs(out, exist_ok=True)

    affs = c.get("affiliations", [])
    authors = []
    for a in c["authors"]:
        name = f'<a href="{esc(a["url"])}">{esc(a["name"])}</a>' if a.get("url") else esc(a["name"])
        sup = ",".join(str(i) for i in a.get("affiliations", []))
        marks = ("*" if a.get("equal") else "") + ("†" if a.get("corresponding") else "")
        authors.append(name + (f"<sup>{sup}{marks}</sup>" if sup or marks else ""))
    affils = "&nbsp;&nbsp;".join(f"<sup>{i}</sup>{esc(x)}" for i, x in enumerate(affs, 1))
    if any(a.get("equal") for a in c["authors"]):
        affils += "&nbsp;&nbsp;<sup>*</sup>Equal contribution"
    if any(a.get("corresponding") for a in c["authors"]):
        affils += "&nbsp;&nbsp;<sup>†</sup>Corresponding author"

    links = []
    if pdf_name(c):
        links.append(("Paper (PDF)", pdf_name(c)))
    if c.get("arxiv_id"):
        links.append(("arXiv", f"https://arxiv.org/abs/{c['arxiv_id']}"))
    links += list((c.get("links") or {}).items())
    links_html = "".join(f'<a href="{esc(u)}">{esc(t)}</a>' for t, u in links)

    teaser = ""
    if c.get("teaser"):
        t = c["teaser"]
        teaser = (f'<figure><img src="{esc(t["image"])}" alt="{esc(t.get("caption", c["short_name"]))}">'
                  f'<figcaption>{esc(t.get("caption", ""))}</figcaption></figure>')
    findings = ""
    if c.get("findings"):
        findings = "<h2>Key Findings</h2>\n" + "\n".join(
            f'<p class="finding"><strong>{esc(f["title"])}</strong>{esc(f["text"])}</p>' for f in c["findings"])

    subtitle = c.get("subtitle") or (c["title"].split(":", 1)[1].strip() if ":" in c["title"] else "")
    og_img = og_image(c)
    fill = {"CANONICAL": f'<link rel="canonical" href="{esc(c["page_url"])}">' if c.get("page_url") else "",
            "TWITTER_CARD": "summary_large_image" if c.get("teaser") else "summary",
            "PAGE_TITLE": esc(page_title(c)), "TLDR_ATTR": esc(c["tldr"]),
            "KEYWORDS_ATTR": esc(", ".join(c.get("keywords", []))), "CITATION_META": citation_meta(c),
            "TITLE_ATTR": esc(c["title"]), "PAGE_URL": esc(c.get("page_url", "")), "OG_IMAGE": og_img,
            "JSON_LD": json_ld(c), "SHORT_NAME": esc(c["short_name"]), "SUBTITLE": esc(subtitle),
            "AUTHORS_HTML": ",&nbsp; ".join(authors), "AFFILS_HTML": affils, "VENUE": esc(c.get("venue", "")),
            "LINKS_HTML": links_html, "TLDR": esc(c["tldr"]), "TEASER_HTML": teaser,
            "ABSTRACT": esc(c["abstract"]),
            # keywords are shown on the page too: structured data should only restate visible content
            "KEYWORDS_HTML": f'<p class="keywords"><strong>Keywords:</strong> {esc(", ".join(c["keywords"]))}</p>' if c.get("keywords") else "", "FINDINGS_HTML": findings, "BIBTEX": esc(bibtex(c)),
            "FOOTER": esc(c.get("footer", "")), "LOGOS_HTML": logos_html(c, out)}
    page = open(template, encoding="utf-8").read()
    for k, v in fill.items():
        page = page.replace("{{" + k + "}}", v)
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(page)
    open(os.path.join(out, "CITATION.cff"), "w", encoding="utf-8").write(citation_cff(c))
    open(os.path.join(out, "bibtex.txt"), "w", encoding="utf-8").write(bibtex(c) + "\n")
    copied = ""
    if c.get("pdf"):
        if os.path.exists(c["pdf"]):
            shutil.copy(c["pdf"], os.path.join(out, pdf_name(c)))
            copied = f"，已复制 PDF：{pdf_name(c)}"
        else:
            copied = f"。注意：找不到 PDF {c['pdf']}，请手动放一份到 {out}/{pdf_name(c)}（citation_pdf_url 要求同目录）"
    print(f"已生成 {out}/index.html、CITATION.cff、bibtex.txt{copied}")
    print("CITATION.cff 请放到代码仓库根目录；index.html 和 PDF 放在同一个目录下发布。")


# ---------------------------------------------------------------- check
class HeadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self.title, self.jsonld, self.text, self._in = [], "", [], [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            self.meta.append((a.get("name") or a.get("property") or "", a.get("content") or ""))
        elif tag in ("title", "script", "style"):
            self._in = (tag, a.get("type", ""))

    def handle_endtag(self, tag):
        if self._in and self._in[0] == tag:
            self._in = None

    def handle_data(self, data):
        if self._in is None:
            self.text.append(data)
        elif self._in[0] == "title":
            self.title += data
        elif self._in == ("script", "application/ld+json"):
            self.jsonld.append(data)


def check(page, arxiv=None):
    p = HeadParser()
    p.feed(open(page, encoding="utf-8").read())
    meta = {}
    for k, v in p.meta:
        meta.setdefault(k.lower(), []).append(v)
    body = re.sub(r"\s+", " ", " ".join(p.text))
    ok, bad = [], []

    def need(cond, good, fix):
        (ok if cond else bad).append(good if cond else fix)

    need(meta.get("citation_title"), "有 citation_title", "缺少 citation_title（Google Scholar 必需）")
    need(meta.get("citation_author"), f"有 {len(meta.get('citation_author', []))} 个 citation_author",
         "缺少 citation_author（每位作者一个标签）")
    dates = meta.get("citation_publication_date") or meta.get("citation_date") or []
    need(dates and re.fullmatch(r"\d{4}(/\d{2}){0,2}", dates[0]), "citation_publication_date 格式正确",
         f"citation_publication_date 缺失或格式不对（应为 YYYY/MM/DD）：{dates[:1]}")
    pdfs = meta.get("citation_pdf_url", [])
    if not pdfs:
        bad.append("缺少 citation_pdf_url（指向同目录下的 PDF）")
    else:
        u = pdfs[0]
        if "arxiv.org" in u:
            bad.append("citation_pdf_url 指向 arxiv.org；Google Scholar 要求 PDF 与页面在同一目录，请放一份本地副本")
        else:
            local = os.path.join(os.path.dirname(os.path.abspath(page)), os.path.basename(urllib.parse.urlparse(u).path))
            need(os.path.exists(local), f"citation_pdf_url 对应的本地 PDF 存在：{os.path.basename(local)}",
                 f"citation_pdf_url 指向的 PDF 不在页面目录里：{os.path.basename(local)}")
    need(meta.get("description"), "有 meta description", "缺少 meta description（建议写 TL;DR）")
    need(meta.get("og:title"), "有 Open Graph 标签", "缺少 og:title / og:description（社交分享预览，顺手项）")
    if p.jsonld:
        try:
            json.loads("".join(p.jsonld))
            ok.append("有可解析的 JSON-LD")
        except Exception:
            bad.append("JSON-LD 无法解析")
    else:
        bad.append("没有 JSON-LD（ScholarlyArticle，顺手项，证据弱）")
    robots = " ".join(meta.get("robots", [])).lower()
    need("noindex" not in robots, "没有 noindex", "页面设置了 noindex，搜索引擎不会收录")
    need(re.search(r"\babstract\b", body, re.I) and len(body.split()) > 150, "页面上有可见的摘要文字",
         "页面上看不到完整摘要（Google Scholar 要求摘要对读者可见）")
    kws = [k.strip() for v in meta.get("keywords", []) for k in v.split(",") if k.strip()]
    for blob in p.jsonld:
        try:
            k = json.loads(blob).get("keywords", "")
            kws += [x.strip() for x in (k if isinstance(k, list) else k.split(",")) if x.strip()]
        except Exception:
            pass
    invisible = sorted({k for k in kws if k.lower() not in body.lower()})
    need(not invisible, "meta / JSON-LD 里的关键词都能在页面上看到",
         "这些关键词只出现在 meta 或 JSON-LD 里、页面上看不到（结构化数据只应复述可见内容）：" + "、".join(invisible))
    need(re.search(r"tl;?dr", body, re.I), "有 TL;DR", "建议在顶部加 2–3 句 TL;DR（任务、方法、关键数字）")
    need(re.search(r"@(inproceedings|article|misc)\s*\{", body), "有 BibTeX", "缺少 BibTeX")
    need(re.search(r"arxiv\.org/abs/", open(page, encoding="utf-8").read()), "链接了 arXiv 页面", "没有链接 arXiv abs 页面")

    if arxiv:
        x = fetch("https://export.arxiv.org/api/query?id_list=" + arxiv)
        m = re.search(r"<entry>.*?<title>(.*?)</title>", x or "", re.S)
        if not m:
            bad.append("没能从 arXiv 取到标题（可能被限流），未检查标题一致性，稍后重试")
        else:
            t = re.sub(r"\s+", " ", m.group(1)).strip()
            mt = (meta.get("citation_title") or [""])[0]
            norm = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
            need(norm(mt) == norm(t), "citation_title 与 arXiv 标题一致",
                 f"citation_title 与 arXiv 标题不一致，可能导致版本分裂：\n    页面：{mt}\n    arXiv：{t}")

    print(f"# 项目页检查：{page}\n\n<title>：{p.title.strip()}\n")
    print("## 需要修复\n" + ("\n".join(f"- {b}" for b in bad) if bad else "- 无"))
    print("\n## 已满足\n" + "\n".join(f"- {o}" for o in ok))
    print("\n另外请确认：站点根目录的 robots.txt 没有屏蔽 OAI-SearchBot、Claude-SearchBot、PerplexityBot 等 AI 搜索爬虫（GitHub Pages 默认没有 robots.txt，即全部允许）。")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("--config", required=True); b.add_argument("--out", required=True)
    b.add_argument("--template", default=TEMPLATE, help="alternative page template with the same placeholders")
    s = sub.add_parser("snippet"); s.add_argument("--config", required=True)
    k = sub.add_parser("check"); k.add_argument("--page", required=True); k.add_argument("--arxiv")
    a = ap.parse_args()
    if a.cmd == "check":
        return check(a.page, a.arxiv)
    c = json.load(open(a.config, encoding="utf-8"))
    if a.cmd == "build":
        if c.get("pdf") and not os.path.isabs(c["pdf"]):
            c["pdf"] = os.path.join(os.path.dirname(os.path.abspath(a.config)), c["pdf"])
        for lg in c.get("logos") or []:
            if lg.get("src") and not os.path.isabs(lg["src"]):
                lg["src"] = os.path.join(os.path.dirname(os.path.abspath(a.config)), lg["src"])
        build(c, a.out, a.template)
    else:
        print(head_snippet(c))


if __name__ == "__main__":
    main()
