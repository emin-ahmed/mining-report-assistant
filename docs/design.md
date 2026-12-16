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
question -> mine, edition, section -> filtered hybrid search -> a share for each report -> best 8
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
| Plain rules read the mines, years and topic from the question | Exact, instant, easy to test, and a mistake can be explained | Asking a language model, which is slower and can guess |
| Reports in a comparison share the 8 places equally | Otherwise one mine takes most of the places | One ranking for all |
| The expected section gets an extra ranking, and so do its tables for reserves and resources | The standard fixes the sections and requires these figures in tables | A strict section filter, or no use of the structure |
| No re-ranking model for now | The target was passed without one, and it is another 2.3 GB model | `BAAI/bge-reranker-v2-m3`, to be tried if the final score is too low |
| A card's id is computed from its report and page | Loading twice replaces cards instead of adding copies | Random ids |
| The newest report of a mine is the default | Older figures are out of date, and look just as convincing | Mixing editions |
| Compare our tables with each report's own list of tables | It is evidence we did not produce ourselves. It exposed 17 tables hidden by a broken font. | Counting only what we found |
| Mark raised digits as `^` | `14.47` with footnote 4 otherwise reads `14.474` | Plain text alone |
| Citations checked by code | A model can invent a quote, and code can detect it | Trusting the model |

## Measured search quality

60 questions in `eval/questions.yaml`, covering 31 mines and 36 reports, written from the PDF pages and not with our own search.
10 have no answer in the reports. The split was drawn at random before the search was tuned: 36 for development and
24 held back for one final score. Four questions already used while building went to development. A question passes only if the top 8 cards include one that holds the answer, for every
report it needs.

Development questions with an answer: 30.

| Change, each added to the one before | Right page | Right card |
|---|---|---|
| Meaning and keywords merged, no filters | 21 | 19 |
| Recognise mines and years | 22 | 20 |
| Equal share for each report | 24 | 22 |
| Leave out empty words such as "what" and "the" | 24 | 23 |
| Prefer the sections that cover the topic | 27 | 26 |
| Prefer tables for reserves and resources | 30 | 30 |

Tried and dropped: removing the mine's name from the question, 22 to 21. With all changes, meaning alone finds 26 right
cards, keywords alone 24.

**Read the 30 out of 30 with care.** The rules were improved on these same questions, and one person wrote both. The
held-back score is the one that counts. As an independent check, the current reserves table, or the page saying there is none,
is now in the top 8 for all 31 mines, in English and in French. Before, it was 29 and 24.

Loading all 24,893 cards took 11 minutes on an RTX 3050. A second load added none. A search takes about 0.1 second.

## Out of scope for the first version

Reading maps and charts, agents, and online hosting.

## Known limits

- Maps and charts are images, so their content is not searchable.
- Where a table ends is inferred from the layout. In a few cases the paragraph after a table stays attached to it. No text is lost.
- Some tables are pasted into the PDF as pictures. They are listed in `quality.md`. Their captions can be found, their figures cannot.
- Figures are kept as printed, including the companies' own typing errors. Known ones are noted in `reports.yaml`.
- Two figures separated by a single space, such as `100 200`, are read as one number by the keyword search, because some reports write thousands that way.
- Some reports write thousands with a space (`3 767`), others with a comma (`3,767`). The text is kept as printed. Keyword search treats both as the same number, and the number checks must do so too.
- A report can hold old figures beside current ones. Ity's 2019 report has a table of "prior" 2018 reserves. The current table now ranks first, but the old one is still among the results.
- Reference lists (section 27) contain French titles, so they attract French questions.
- The topic list is written by hand in English and French. A question with unusual words gets no section preference.
- A mine that is not in the collection is not noticed by the search. The answer step must say so.
