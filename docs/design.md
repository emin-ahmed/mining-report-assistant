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
                                     |
     FastAPI server -> React page: the answer beside the page of the report, quoted words marked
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
| For reserves and resources, the table that best matches the categories of the standard (measured, indicated, inferred; proven, probable) takes the first place, passing over a table of one part of the mine | A short table that repeats the word "resources", such as resources in stockpiles, outranked the statement itself at Essakane | Letting the merged ranking decide alone |
| For a question about figures, the claims from tables are shown before the claims from prose | A reader asked for figures. Sentences that say where they are reported came first in a live answer | The model's order |
| The expected section gets an extra ranking, and so do its tables for reserves and resources | The standard fixes the sections and requires these figures in tables | A strict section filter, or no use of the structure |
| No re-ranking model for now | The target was passed without one, and it is another 2.3 GB model | `BAAI/bge-reranker-v2-m3`, to be tried if the final score is too low |
| A card's id is computed from its report and page | Loading twice replaces cards instead of adding copies | Random ids |
| The newest report of a mine is the default | Older figures are out of date, and look just as convincing | Mixing editions |
| Compare our tables with each report's own list of tables | It is evidence we did not produce ourselves. It exposed 17 tables hidden by a broken font. | Counting only what we found |
| Mark raised digits as `^` | `14.47` with footnote 4 otherwise reads `14.474` | Plain text alone |
| Citations checked by code | A model can invent a quote, and code can detect it | Trusting the model, or asking a second model, which can be wrong too |
| The model returns claims in a fixed form: card, quotes, sentence | Code can only check what it can find | Free text with page numbers in it |
| A failed claim is sent back once, with the reason, then removed | Most failures are copying slips, and the model can repair them | Showing it with a warning |
| Our code, not the model, writes the mine, date, table and page | The model cannot get them wrong | Asking the model for the source |
| The date of the figures comes from the title of the table | Tasiast's October 2019 report gives reserves of 31 December 2018 | The date of the report only |
| In French answers, numbers are rewritten after the check: `102,831` becomes `102 831` | A French reader takes `102,831` for a little over one hundred | Keeping the English form |
| DeepSeek V4.1 Flash writes the answers | As accurate as Qwen on our questions, with shorter answers and no second attempt needed | `qwen4-35b-a3b`, cheaper and faster. Mistral Large 4.0 was dropped after three trial questions: about ten times the price and a licence with a restriction |
| A server and a separate page | Another program, such as a mine's own website, can use the server without the page | Streamlit, quicker to write, but the page and the program are one |
| The answer is one text, followed by its sources. The copied words are folded under each source, and the yellow marks are only on the page | A reader wants the answer first. Three blocks with three yellow quotes read as three answers | One block per claim, as first built |
| Dark slate behind the page of the report, pale paper for the question and the answer, and yellow only for words copied from a report | On a dark ground the white page stands out, as in PDF readers. A light ground was tried and flattened the screen. A dark green was tried first; the slate was preferred as more neutral. The lowest text contrast is 5.7 to 1 | A light theme throughout, or the usual blue |
| The first screen says in four lines how an answer is made | A newcomer should not have to read the README to trust or distrust the tool | A help page |
| The page of the report takes two thirds of the screen, and the divider between the two panels can be dragged. The position is kept in the browser | The page is where a reader checks an answer. Tables are wide | Fixed halves |
| Earlier questions and their answers are kept in the browser, not on the server | Looking at an answer again costs nothing and sends nothing. The server keeps no record of who asked what | A history on the server, which would need accounts |
| The page of the report is shown beside the answer, with the quoted words marked | The checks prove where a figure comes from, not that the sentence describes it well. The reader must be able to judge in seconds | A link to the PDF |
| The place of a quote is found again in the PDF, not asked from the model | It cannot be invented. All 163 quotes of the development answers were located | Coordinates given by the model |
| The page has one question box and no choice of mine or report | Finding the right report is the work of the search. The mine, country and year are read from the question | Lists to choose from, which were built first and then removed |
| The page says how many passages were searched, and in which reports | A question that names a mine is searched in that mine's report only, and the reader should know | Always announcing the size of the whole collection |
| Filters remain in the server and the command line. They are strict, and the answer says what they leave out | A question about Fekola with the filter on Chirano must not be answered with Chirano's figures | Letting the question override the filter |
| At home, the server listens on this computer only. On a server, only Caddy can be reached, under the declared name | It has no accounts, and each question costs a little money | Opening it directly |
| A limit per visitor and per day, and a spending limit on the key | A public page is also visited by robots. The first two are in memory and forgotten at a restart, the third is kept by OpenRouter | Accounts for visitors |
| What differs between machines is read from the environment | The same code and the same image run everywhere | A configuration file for each machine |
| The image has the processor-only torch, and neither the reports nor the model | Rented servers have no graphics card. Search takes 0.3 s without one. The data is large and belongs to the machine | One image with everything, over 5 GB |
| The log has one line for each question, without the question or the visitor | Enough to see failures, cost and speed | Keeping the questions, which would need the visitors' agreement |
| Only hosts that do not keep or train on the data | A habit worth having, even though these reports are public | Any host |

## Measured search quality

60 questions in `eval/questions.yaml`, covering 31 mines and 36 reports, written from the PDF pages and not with our own search.
10 have no answer in the reports. The split was drawn at random before the search was tuned: 36 for development and
24 held back for one final score. Four questions already used while building went to development. A question passes only if the top 8 cards include one that holds the answer, for every
report it needs.

Development questions with an answer: 32. Two, about mineral resources, were added on 18 December 2026 after a live question showed the Essakane resource statement missing from the 8 cards. The held-back questions have not changed.

| Change, each added to the one before | Right page | Right card |
|---|---|---|
| Meaning and keywords merged, no filters | 21 | 19 |
| Recognise mines and years | 22 | 20 |
| Equal share for each report | 24 | 22 |
| Leave out empty words such as "what" and "the" | 24 | 23 |
| Prefer the sections that cover the topic | 27 | 26 |
| Prefer tables for reserves and resources | 30 | 30 |
| The statement table takes the first place, found with the categories of the standard | 32 of 32 | 32 of 32 |

Tried and dropped: removing the mine's name from the question, 22 to 21. With all changes, meaning alone finds 26 right
cards, keywords alone 24.

**Read the 30 out of 30 with care.** The rules were improved on these same questions, and one person wrote both. The
held-back score is the one that counts. As an independent check, the current reserves table, or the page saying there is none,
is now in the top 8 for all 31 mines, in English and in French. Before, it was 29 and 24.

Loading all 24,893 cards took 11 minutes on an RTX 3050. A second load added none. A search takes about 0.1 second.

## Measured answer quality

36 development questions, 6 of them without an answer in the reports. An answer is right if it cites the right report and says every
expected figure or fact (`says` in `eval/questions.yaml`). Any claim about another mine makes it wrong.

| | DeepSeek V4.1 Flash | Qwen4 35B |
|---|---|---|
| Right, graded automatically at first | 33 | 32 |
| Right, after comparing the disputed answers with the PDFs | 36 | 36 |
| Unanswerable questions refused | 6 of 6 | 6 of 6 |
| Answers about the wrong mine | 0 | 0 |
| Claims per answer | 1.4 | 1.8 |
| Questions that needed a second attempt | 0 | 2 |
| Median time | 4.2 s | 2.5 s |
| Cost of the 36 questions | $0.025 | $0.014 |

The rules given to the model were changed after this grading: resources are answered from the statement table, the most direct claim comes first, and sentences that only say where figures are reported are left out. The credit then ran out, so the new rules were measured with a free model.

**GLM-5.3 on OpenRouter's free tier**, 18 December 2026, 38 development questions, the two about resources included, with the new rules: 36 right, 2 incomplete, 0 wrong, 6 of 6 unanswerable refused. 1.7 claims per answer, 2 second attempts, median 4.6 s, free. The two incomplete answers: Séguéla's "no reserves" written in French to an English question, which the grader does not accept; and the Fekola and Loulo-Gounkoto comparison, where the model twice gave the reserves of Loulo alone as those of Loulo-Gounkoto, the check removed the claim both times, and the answer said that nothing checked was found for Loulo-Gounkoto. That answer showed that the statement-table rule had picked the table of Loulo alone; the rule now passes over a table of one part of a mine, and Loulo-Gounkoto's first card is Table 1-2, the reserves of the whole mine. Free hosts may keep what is sent, so the data policy is opened for free models only.

**Why the first grades were lower.** The expected answers were too narrow. For example, Essakane's solar plant was expected as 15 MW and
the report says 14.92. All seven disputed grades, on four questions, were compared with the PDF pages, and the expected answers
were widened. This is allowed on development questions only. The expected answers of the held-back questions were written before
any model was scored, and have not changed since.

### Trying to fool the checks

`eval/forge.py` damages the 98 good claims of both models on purpose and counts how many are refused. No good claim was refused.

| Forgery | Refused |
|---|---|
| One digit changed in the sentence | 90 of 90 |
| One digit changed in each quote | 92 of 92 |
| Quote said to come from another report | 98 of 98 |
| Another mine named | 97 of 97 |
| Reserves called resources | 37 of 37 |
| Real figure from elsewhere on the same card | 83 of 86 |
| Two figures of one table row swapped | 70 of 92 |
| Two figures of a sentence swapped, with different units | 7 of 7 |
| Two other figures swapped | 202 of 339 |

One kind of mistake was missed by this test and seen later in a live answer: the reserves of Loulo alone, 43.77 Mt, given as those of
Loulo-Gounkoto, 66.97 Mt. Every figure was on the page. A rule now refuses a table of one part when the sentence names the whole mine.
It refuses that answer, and none of the 98 good claims.

The order and unit rules were added because of this test: at first, only 4 of 49 swaps were refused. What still passes is mostly parts of dates
that change places, and two figures with the same unit in one sentence.

## Out of scope for the first version

Reading maps and charts, agents and user accounts.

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
- A mine that is not in the collection is not noticed by the search. The answer step refuses, and lists the mines it covers.
- The checks prove where a figure comes from. They do not prove that the sentence describes it well: two percentages of one sentence can be swapped.
- A question that asks for a list, such as "which mines use solar power?", gets an incomplete one. Only the 8 best passages are read: a trial found Guelb Moghrein and Fekola, and missed Essakane and Kibali. The page warns that other mines may match. Finding one mine in the whole collection works in the two trials made so far.
- A table of one pit or one deposit can still be given as the whole mine, when the name of the mine is not made of its parts. The title of the table is usually quoted, which lets the reader see it.
- A mistake printed in a report is repeated. Table 15-25 of Loulo-Gounkoto is titled "Open Pit" but also counts the underground mines.
- The same question can be worded a little differently from one day to the next, because OpenRouter chooses the host.
