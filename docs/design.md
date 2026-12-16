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
| Citations checked by code | A model can invent a quote, and code can detect it | Trusting the model |

## Out of scope for the first version

Reading maps and charts, agents, and online hosting.

## Known limits

- Maps and charts are images, so their content is not searchable.
- Where a table ends is inferred from the layout. In a few cases the paragraph after a table stays attached to it. No text is lost.
- Some reports write thousands with a space (`3 767`), others with a comma (`3,767`). The text is kept as printed, so search and number checks must treat both as the same number.
