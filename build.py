"""Build the static website from publications.json with Python 3.10 or later."""

from html import escape
from itertools import groupby
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
BASE = "https://uderwood-tz.github.io/"
NAME = "Ze Tao"
ORCID = "https://orcid.org/0009-0004-0202-3641"
SCHOLAR = "https://scholar.google.com/citations?user=2n3C9j4AAAAJ"
GITHUB = "https://github.com/Uderwood-TZ"
INSTITUTION = "Changchun University of Science and Technology"
HOME_DESC = ("Ze Tao’s research in quantum integrable systems and scientific machine learning. "
             "Journal publications on spin chains, Hubbard models and physics-informed PDE solvers.")
TOPICS = {
    "integrable": ("Quantum integrable systems",
                   "Yang–Baxter and reflection equations, XXZ and XYZ spin chains, "
                   "open XY Hamiltonians, and lattice constructions for Hubbard models."),
    "learning": ("Scientific machine learning",
                 "Physics-informed neural networks for coupled PDEs, discontinuities, "
                 "and fluid dynamics."),
    "applications": ("Applied modeling",
                     "Electrochemical surrogate models and fluorescence-based process monitoring."),
}
TOPIC_FILTERS = {
    "integrable": "Integrable systems",
    "learning": "Scientific machine learning",
    "applications": "Applied modeling",
}
PERSON_ID = BASE + "#ze-tao"
PUBLICATION_FILTER_SCRIPT = """<script>
(() => {
  const publications = document.querySelector('#publications');
  const filters = [...publications.querySelectorAll('[data-filter]')];
  const topic = new URLSearchParams(window.location.search).get('topic');
  if (!topic || !filters.some(link => link.dataset.filter === topic)) return;

  for (const link of filters) {
    if (link.dataset.filter === topic) {
      link.setAttribute('aria-current', 'true');
    } else {
      link.removeAttribute('aria-current');
    }
  }
  for (const year of publications.querySelectorAll('.year-group')) {
    const papers = [...year.querySelectorAll('[data-topic]')];
    for (const paper of papers) paper.hidden = paper.dataset.topic !== topic;
    year.hidden = papers.every(paper => paper.hidden);
    publications.querySelector(`.year-nav a[href="#${year.id}"]`).hidden = year.hidden;
  }
})();
</script>"""


def meta(name, value, attribute="name"):
    return f'<meta {attribute}="{name}" content="{escape(str(value), quote=True)}">' if value else ""


def a(url, label):
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def page_path(paper):
    return f"paper-{paper['slug']}.html"


def shell(title, description, content, schema, *, path="", paper_head=None, index=True):
    prefix = "./"
    paper = paper_head is not None
    canonical = f'<link rel="canonical" href="{BASE}{path}">' if index else ""
    metadata = "\n".join(filter(None, [
        meta("description", description), meta("robots", "" if index else "noindex"),
        meta("og:type", "article" if paper else "website", "property"),
        meta("og:title", title, "property"),
        meta("og:url", BASE + path, "property") if index else "",
        meta("og:description", description, "property"),
        meta("og:image", BASE + "ze-tao.jpg", "property") if not paper and index else "",
    ]))
    graph = json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c")
    structured = f'<script type="application/ld+json">{graph}</script>' if schema else ""
    main_class = ' class="paper-page"' if paper else ""
    head = paper_head or f"<title>{escape(title)}</title>\n{metadata}\n{canonical}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{head}
<link rel="stylesheet" href="{prefix}style.css">
{structured}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="site-header-inner">
    <a class="brand" href="{prefix}index.html">Ze Tao</a>
    <nav aria-label="Main navigation">
      <a href="{prefix}index.html#research">Research</a>
      <a href="{prefix}index.html#publications">Publications</a>
    </nav>
  </div>
</header>
<main id="main"{main_class}>
{content}
</main>
<footer class="site-footer">Ze Tao <span aria-hidden="true">·</span> {a(ORCID, "ORCID")}</footer>
</body>
</html>
"""


def bibliographic_line(paper):
    publication = f"<cite>{escape(paper['journal'])}</cite>"
    if paper["volume"]:
        publication += " " + escape(paper["volume"])
        if paper["issue"]:
            publication += f"({escape(paper['issue'])})"
    locator = paper["article_number"] or paper["pages"]
    if locator:
        publication += ", " + escape(locator.replace("-", "–"))
    return f"{publication} ({paper['year']})"


def home(papers):
    counts = Counter(paper["topic"] for paper in papers)
    research = []
    filters = [f'<a href="./#publications" data-filter="all" aria-current="true">All ({len(papers)})</a>']
    for key, (label, description) in TOPICS.items():
        target = f"?topic={key}#publications"
        count = counts[key]
        paper_label = "paper" if count == 1 else "papers"
        research.append(f"<li><strong>{escape(label)}.</strong> {escape(description)} "
                        f'<a class="topic-link" href="{target}" aria-label="View all {count} {paper_label} in '
                        f'{escape(label)}">View all {count} {paper_label} →</a></li>')
        filters.append(f'<a href="{target}" data-filter="{key}">{escape(TOPIC_FILTERS[key])} ({count})</a>')
    archive = []
    years = []
    for year, entries in groupby(papers, key=lambda paper: paper["year"]):
        years.append(a(f"#year-{year}", str(year)))
        records = []
        for paper in entries:
            authors = ", ".join(escape(name) for name in paper["authors"])
            article = a(page_path(paper), paper["title"])
            records.append(f'<li data-topic="{paper["topic"]}"><div class="publication-title">{article}</div>'
                           f'<div class="paper-meta">{authors}. {bibliographic_line(paper)}.</div></li>')
        archive.append(f'<div class="year-group" id="year-{year}"><h3>{year}</h3>'
                       f'<ul class="publication-list">{"".join(records)}</ul></div>')
    profile_links = "".join([a(ORCID, "ORCID"), a(SCHOLAR, "Google Scholar"), a(GITHUB, "GitHub")])
    content = f"""<section class="intro" aria-labelledby="name">
  <div class="intro-identity">
    <h1 id="name">Ze Tao <span lang="zh-Hans">陶泽</span></h1>
    <p class="affiliation">School of Physics<br>{INSTITUTION}</p>
  </div>
  <img class="portrait" src="./ze-tao.jpg" alt="Portrait of Ze Tao" width="650" height="650">
  <p class="bio">I study quantum integrable systems and scientific machine learning. My work includes exact
  constructions for quantum spin chains and lattice fermion models, and physics-informed methods for solving
  partial differential equations.</p>
  <div class="inline-links profile-links">{profile_links}</div>
</section>
<section class="home-section" id="research" aria-labelledby="research-heading">
  <h2 id="research-heading">Research</h2>
  <ul class="research-list">{"".join(research)}</ul>
</section>
<section class="home-section" id="publications" aria-labelledby="publications-heading">
  <h2 id="publications-heading">Publications</h2>
  <nav class="publication-filters" aria-label="Filter publications by research area">{"".join(filters)}</nav>
  <div class="inline-links year-nav" aria-label="Jump to publication year">{"".join(years)}</div>
  {"".join(archive)}
</section>
{PUBLICATION_FILTER_SCRIPT}"""
    schema = {
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "url": BASE,
        "mainEntity": {"@type": "Person", "@id": PERSON_ID, "name": NAME,
                       "alternateName": "陶泽", "image": BASE + "ze-tao.jpg",
                       "affiliation": {"@type": "EducationalOrganization", "name": INSTITUTION},
                       "sameAs": [ORCID, SCHOLAR, GITHUB]},
    }
    return shell("Ze Tao | Academic Homepage", HOME_DESC, content, schema)


def bibtex(paper):
    fields = {
        "author": " and ".join(paper["bib_authors"]),
        "title": "{" + paper["title"] + "}",
        "journal": paper["journal"],
        "year": paper["year"],
        "volume": paper["volume"],
        "number": paper["issue"],
        "pages": (paper["pages"] or "").replace("-", "--") if not paper["article_number"] else None,
        "eid": paper["article_number"],
        "doi": paper["doi"],
        "url": "https://doi.org/" + paper["doi"],
    }
    lines = [f"  {key} = {{{value}}}" for key, value in fields.items() if value]
    return f"@article{{tao{paper['year']}-{paper['slug']},\n" + ",\n".join(lines) + "\n}"


def paper_geo_head(paper):
    """Use the original Paper-GEO snippet and add journal-specific fields."""
    path = page_path(paper)
    doi_url = "https://doi.org/" + paper["doi"]
    config = {
        "title": paper["title"],
        "authors": [{"name": name, **({"url": ORCID} if name == NAME else {})}
                    for name in paper["authors"]],
        "venue": f'{paper["journal"]} {paper["year"]}',
        "publication_date": paper["date"].replace("-", "/"),
        "page_url": BASE + path,
        "links": {"Journal DOI": doi_url},
        "arxiv_id": paper["arxiv"].rsplit("/", 1)[-1] if paper["arxiv"] else None,
        "keywords": paper["terms"],
        "tldr": paper["summary"],
        "abstract": paper.get("abstract", "") if paper.get("abstract_version") != "preprint" else "",
    }
    with tempfile.TemporaryDirectory() as temp:
        config_file = Path(temp) / "paper.json"
        config_file.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        upstream_head = subprocess.run(
            [sys.executable, "-I", "-X", "utf8", str(ROOT / "paper_geo_project_page.py"),
             "snippet", "--config", str(config_file)],
            check=True, capture_output=True, encoding="utf-8",
        ).stdout

    marker = '<script type="application/ld+json">'
    before_schema, found, after = upstream_head.partition(marker)
    if not found:
        raise ValueError(f"Paper-GEO did not emit structured data for {paper['doi']}")
    schema = json.loads(after.partition("</script>")[0])
    schema.update({
        "identifier": {"@type": "PropertyValue", "propertyID": "DOI", "value": paper["doi"]},
        "isPartOf": {"@type": "Periodical", "name": paper["journal"]},
        "description": paper["summary"],
        "inLanguage": "en",
    })
    if not config["abstract"]:
        schema.pop("abstract", None)
    for author in schema["author"]:
        if author["name"] == NAME:
            author.update({"@id": PERSON_ID, "sameAs": ORCID})
    added = [
        meta("citation_journal_title", paper["journal"]), meta("citation_doi", paper["doi"]),
        meta("citation_volume", paper["volume"]), meta("citation_issue", paper["issue"]),
        meta("og:url", BASE + path, "property"),
    ]
    if paper["article_number"]:
        added.append(meta("citation_firstpage", paper["article_number"]))
    elif paper["pages"]:
        start, _, end = paper["pages"].partition("-")
        added.extend([meta("citation_firstpage", start), meta("citation_lastpage", end)])
    if paper.get("hosted_pdf"):
        # The original snippet assumes a directory URL. These pages have flat .html URLs.
        pdf_url = BASE + paper["hosted_pdf"]
        added.append(meta("citation_pdf_url", pdf_url))
        schema.update({"license": paper["license"], "encoding": {
            "@type": "MediaObject", "contentUrl": pdf_url, "encodingFormat": "application/pdf",
        }})
    details = "\n".join(filter(None, added))
    structured = json.dumps(schema, ensure_ascii=False, indent=2).replace("<", "\\u003c")
    return f"{before_schema}{details}\n{marker}\n{structured}\n</script>"


def render_abstract(paper, terms):
    text = paper.get("abstract")
    if not text:
        doi = "https://doi.org/" + paper["doi"]
        return ('<section aria-labelledby="abstract"><h2 id="abstract">Abstract</h2>'
                f'<p>{a(doi, "Read the abstract at the journal")}</p></section>')
    source = paper.get("abstract_source") or "https://doi.org/" + paper["doi"]
    if paper.get("abstract_version") == "preprint":
        notice = a(source, "Abstract from the arXiv preprint")
    elif paper.get("hosted_pdf"):
        notice = f'{a(source, "Published abstract")} and PDF released under {a(paper["license"], "CC BY 4.0")}.'
    elif paper.get("abstract_license"):
        notice = f'{a(source, "Published abstract")} released under {a(paper["abstract_license"], "CC BY-NC 4.0")}.'
    else:
        notice = a(source, "Published abstract")
    markup = escape(text)
    if paper["slug"] == "fluorescence-apple-boiling":
        markup = markup.replace("𝜒2", "χ<sup>2</sup>").replace("𝑅2", "R<sup>2</sup>").replace("B2", "B<sub>2</sub>")
    elif paper["slug"] == "hubbard-tetrahedral-branches":
        markup = markup.replace("H_L", "<i>H</i><sub><i>L</i></sub>")
    elif paper["slug"] == "open-xy-nonsemisimple-boundary":
        markup = markup.replace("u^2", "<i>u</i><sup>2</sup>")
    return (f'<section aria-labelledby="abstract"><h2 id="abstract">Abstract</h2>'
            f'<p>{markup}</p><p class="paper-meta">{notice}</p>'
            f'<ul class="topics" aria-label="Topics">{terms}</ul></section>')


def paper_page(paper):
    doi_url = "https://doi.org/" + paper["doi"]
    links = [a(doi_url, "Publisher (DOI)")]
    if paper["arxiv"]:
        links.append(a(paper["arxiv"], "arXiv preprint"))
    if paper.get("hosted_pdf"):
        links.append(a(paper["hosted_pdf"], "Published PDF"))
    elif paper["open_full_text"] and paper["open_full_text"] != doi_url:
        links.append(a(paper["open_full_text"], "Open full text"))
    if paper.get("code"):
        links.append(a(paper["code"], "Code"))
    authors = ", ".join(escape(name) for name in paper["authors"])
    terms = "".join(f"<li>{escape(term)}</li>" for term in paper["terms"])
    source_links = a(paper["openalex"], "OpenAlex record")
    findings = "".join(f"<li>{escape(finding)}</li>" for finding in paper.get("findings", []))
    findings_section = (f'<section aria-labelledby="findings"><h2 id="findings">Key findings</h2>'
                        f'<ul>{findings}</ul></section>') if findings else ""
    abstract_section = render_abstract(paper, terms)
    content = f"""<article>
  <p class="back">{a("./index.html#publications", "← All publications")}</p>
  <h1>{escape(paper["title"])}</h1>
  <div class="paper-meta">
    <p>{authors}</p>
    <p>{bibliographic_line(paper)}</p>
  </div>
  <div class="inline-links">{"".join(links)}</div>
  {abstract_section}
  {findings_section}
  <section aria-labelledby="citation"><h2 id="citation">BibTeX</h2>
    <pre><code>{escape(bibtex(paper))}</code></pre>
    <div class="inline-links">{source_links}</div>
  </section>
</article>"""
    return shell(paper["title"], paper["summary"], content, {}, paper_head=paper_geo_head(paper))


def build():
    papers = json.loads((ROOT / "publications.json").read_text(encoding="utf-8"))
    (ROOT / "index.html").write_text(home(papers), encoding="utf-8")
    (ROOT / "404.html").write_text(shell("Page not found | Ze Tao", "", "<h1>Page not found</h1>"
                                       '<p><a href="https://uderwood-tz.github.io/">Academic homepage</a></p>',
                                       {}, path="404.html", index=False).replace('href="./', 'href="/'),
                                  encoding="utf-8")
    for paper in papers:
        (ROOT / page_path(paper)).write_text(paper_page(paper), encoding="utf-8")
    urls = "".join(f"  <url><loc>{BASE}{path}</loc></url>\n" for path in ["", *(page_path(p) for p in papers)])
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                     '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + urls + "</urlset>\n", encoding="utf-8")


if __name__ == "__main__":
    build()
