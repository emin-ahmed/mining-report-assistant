# Design

## Purpose

Mining engineers look up figures in public technical reports that run to hundreds of pages each. This tool answers
questions about African mines from those reports and gives the report and page for every fact. If the reports do not
contain the answer, it says so. The first user is a site or technical services engineer who needs exact figures.

## Flow

```
PDFs -> pages -> sections 1-27 -> passages (tables kept whole, with their notes)
                                     |
              Qdrant: meaning vector + keyword vector + labels (mine, date, edition, section, page)
                                     |
question -> mine, edition, section -> filtered hybrid search -> re-rank -> best passages
                                     |
     open-weight model writes claims, each with a passage ID and an exact quote
                                     |
     code checks every quote and number -> answer with report and page, or "not in the reports"
```

## Decisions

| Decision | Reason | Alternative not chosen |
|---|---|---|
| Find sections by heading, then confirm with page numbering | Heading styles differ between companies. Two independent sources catch mistakes. | Headings alone: numbered steps and table rows look like headings |
| Keep tables whole, with notes | Notes state the gold price, the ownership basis, and whether resources include reserves | Fixed-size pieces, which separate numbers from their meaning |
| Keep the visual layout of tables | Column position carries meaning, and empty cells stay empty | Joining cells with separators, which shifts values when a cell is empty |
| `pdftotext` for extraction | Accurate on these reports, fast, easy to install | PyMuPDF, whose AGPL licence restricts reuse |
| Pin every PDF by hash | A company can replace a file without notice, which would break page references | Trusting the link |
| Qdrant vector database | Filters by mine, year and section, hybrid search, and adding reports without a rebuild | An in-memory array, which would also be fast enough at this size |
| Mine and edition filter strictly, section only guides | A figure from the wrong mine is a serious error. A wrong section guess must not hide the right page. | Strict section filters |
| Search by meaning and by keywords, then merge the two rankings | Meaning finds paraphrases and French questions. Keywords find exact terms and figures. | Meaning alone, which is weak on figures and on terms such as AISC |
| `BAAI/bge-m3` for meaning | Open (MIT), runs on a 6 GB graphics card, reads French and English, accepts long tables | A hosted embedding service, which costs money and sends text elsewhere |
| Our own keyword vectors | `3,767`, `3 767` and `3767` must be one word, and general tools split them | A ready-made BM25 library |
| Each card states its mine, country, date and section before it is embedded | A reserves table rarely names its own mine, and most reports have a similar one | Embedding the bare table |
| A card's id is computed from its report and page | Loading twice replaces cards instead of adding copies | Random ids |
| The newest report of a mine is the default | Older figures are out of date, and look just as convincing | Mixing editions |
| Compare our tables with each report's own list of tables | It is evidence we did not produce ourselves. It exposed 17 tables hidden by a broken font. | Counting only what we found |
| Mark raised digits as `^` | `14.47` with footnote 4 otherwise reads `14.474` | Plain text alone |
| Citations checked by code | A model can invent a quote, and code can detect it | Trusting the model |

## First search trial

A quick check before the real test set exists, on the newest report of each of 31 mines, with the mine filter on. These
are rough automatic checks, not the project's measured score.

| Question | Success means | Meaning | Keywords | Both |
|---|---|---|---|---|
| What are the proven and probable mineral reserves at [mine]? | Current reserves table, or the page saying there are none, in the top 8 | 17 | 31 | 29 |
| The same in French | Same | 21 | 23 | 24 |
| Where does the site get its electricity? | First card is about power supply | 22 | 8 | 18 |
| The same in French | Same | 21 | 4 | 17 |

Keywords win when the question uses the report's own words. Meaning wins when it does not. Merging is the safest of the
three, but not the best on every question, so a re-ranker and better question handling come next.

Loading all 24,893 cards took 11 minutes on an RTX 3050. A second load added none and took 20 seconds. The approximate
search returned 99.8% of the cards that an exact search returns.

## Out of scope for the first version

Reading maps and charts, agents, and online hosting.

## Known limits

- Maps and charts are images, so their content is not searchable.
- Where a table ends is inferred from the layout. In a few cases the paragraph after a table stays attached to it. No text is lost.
- Some tables are pasted into the PDF as pictures. They are listed in `quality.md`. Their captions can be found, their figures cannot.
- Figures are kept as printed, including the companies' own typing errors. Known ones are noted in `reports.yaml`.
- Two figures separated by a single space, such as `100 200`, are read as one number by the keyword search, because some reports write thousands that way.
- Some reports write thousands with a space (`3 767`), others with a comma (`3,767`). The text is kept as printed. Keyword search treats both as the same number, and the number checks must do so too.
- A report can hold old figures beside current ones. Ity's 2019 report has a table of "prior" 2018 reserves, and it ranks first for the reserves question.
- Reference lists (section 27) contain French titles, so they attract French questions.
- Years in a question are not yet understood. Comparing two editions needs the `--all-editions` option.
