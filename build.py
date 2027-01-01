"""Build the static website from publications.json with Python 3.10 or later."""

from html import escape
from itertools import groupby
from collections import Counter
import json
from pathlib import Path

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


def shell(title, description, content, schema, *, path="", cite=(), paper=False, index=True):
    prefix = "./"
    canonical = f'<link rel="canonical" href="{BASE}{path}">' if index else ""
    metadata = "\n".join(filter(None, [
        meta("description", description), meta("robots", "" if index else "noindex"),
        meta("og:type", "article" if paper else "website", "property"),
        meta("og:title", title, "property"),
        meta("og:url", BASE + path, "property") if index else "",
        meta("og:description", description, "property"),
        meta("og:image", BASE + "ze-tao.jpg", "property") if not paper and index else "",
        *(meta(key, value) for key, value in cite),
    ]))
    graph = json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c")
    structured = f'<script type="application/ld+json">{graph}</script>' if schema else ""
    main_class = ' class="paper-page"' if paper else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
{metadata}
{canonical}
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


def paper_page(paper):
    path = page_path(paper)
    doi_url = "https://doi.org/" + paper["doi"]
    links = [a(doi_url, "Publisher (DOI)")]
    if paper["arxiv"]:
        links.append(a(paper["arxiv"], "arXiv preprint"))
    if paper["open_full_text"] and paper["open_full_text"] != doi_url:
        links.append(a(paper["open_full_text"], "Open full text"))
    if paper.get("code"):
        links.append(a(paper["code"], "Code"))
    authors = ", ".join(escape(name) for name in paper["authors"])
    terms = "".join(f"<li>{escape(term)}</li>" for term in paper["terms"])
    source_links = a(paper["openalex"], "OpenAlex record")
    content = f"""<article>
  <p class="back">{a("./index.html#publications", "← All publications")}</p>
  <h1>{escape(paper["title"])}</h1>
  <div class="paper-meta">
    <p>{authors}</p>
    <p>{bibliographic_line(paper)}</p>
  </div>
  <div class="inline-links">{"".join(links)}</div>
  <section aria-labelledby="summary"><h2 id="summary">Research summary</h2>
    <p>{escape(paper["summary"])}</p>
    <ul class="topics" aria-label="Topics">{terms}</ul>
  </section>
  <section aria-labelledby="citation"><h2 id="citation">BibTeX</h2>
    <pre><code>{escape(bibtex(paper))}</code></pre>
    <div class="inline-links">{source_links}</div>
  </section>
</article>"""
    authors_schema = [
        {"@type": "Person", "name": name, **({"@id": PERSON_ID, "sameAs": ORCID} if name == NAME else {})}
        for name in paper["authors"]
    ]
    schema = {
        "@context": "https://schema.org", "@type": "ScholarlyArticle",
        "headline": paper["title"], "author": authors_schema,
        "url": BASE + path, "sameAs": [doi_url] + ([paper["arxiv"]] if paper["arxiv"] else []),
        "identifier": {"@type": "PropertyValue", "propertyID": "DOI", "value": paper["doi"]},
        "datePublished": paper["date"], "inLanguage": "en",
        "description": paper["summary"], "keywords": paper["terms"],
        "isPartOf": {"@type": "Periodical", "name": paper["journal"]},
    }
    # Google Scholar citation dates use slashes. Keep the precision of the publisher record.
    cite = [("citation_title", paper["title"]), ("citation_publication_date", paper["date"].replace("-", "/")),
            ("citation_journal_title", paper["journal"]), ("citation_doi", paper["doi"]),
            ("citation_volume", paper["volume"]), ("citation_issue", paper["issue"])]
    if paper["article_number"]:
        cite.append(("citation_firstpage", paper["article_number"]))
    elif paper["pages"]:
        start, _, end = paper["pages"].partition("-")
        cite.extend([("citation_firstpage", start), ("citation_lastpage", end)])
    cite.extend(("citation_author", name) for name in paper["authors"])
    return shell(f"{paper['title']} | Ze Tao", paper["summary"], content, schema, path=path, cite=cite, paper=True)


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
