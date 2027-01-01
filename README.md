# Ze Tao’s academic website

The English-language homepage and individual publication pages are published from the root of `main` on GitHub Pages.

Edit `publications.json` and run `python build.py` to regenerate the HTML and sitemap. Add an entry using the same fields as the other publications, keep entries sorted by date, and retain the existing slugs so stable links continue to work. If removing a publication page, remove its old HTML file as well. `style.css` controls the typography and layout.

Publication records originate from [ORCID](https://orcid.org/0009-0004-0202-3641) and were checked against Crossref and OpenAlex. Each abstract links to its source. An arXiv abstract is identified as such when the journal abstract is unavailable. The short search descriptions and key findings are written for this site. Bibliographic dates follow the Crossref journal records. Open-access publisher PDFs and abstracts reproduced here carry the license noted on the article page.

The build uses the original `project_page.py snippet` command from [Paper-GEO](https://github.com/zhrli324/paper-geo/tree/d3a9c767c0f841138fc1c425c29f17a13f3ae489). The MIT-licensed source is included as `paper_geo_project_page.py` with its original license. The site build preserves the journal DOI, volume and article number in addition to the generated metadata.
