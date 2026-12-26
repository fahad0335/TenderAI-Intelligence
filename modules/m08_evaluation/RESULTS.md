# TenderAI | Retrieval evaluation

**MiniLM + FAISS retrieved supporting evidence in the first three passages for 13 of 15 questions (86.7%).** A keyword overlap search retrieved the evidence for 15 of 15 questions on this small, vocabulary-heavy exercise. The current RAG pipeline sends the first three vector matches to Gemini.

## What was measured

We used the [September 2025 PSEB Phase-I RFP](https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf), with 71 pages, 137 chunks and 163 passages after fitting the encoder's input length. The index uses inner product on normalized 384-dimensional MiniLM vectors. FAISS does the vector search. These scores describe the complete retrieval setup, including the encoder and passage boundaries.

The 15 English questions each target one requirement. A hit must include the expected page, clause markers and key facts in a single passage. Repeated chunks cannot give multiple points. The comparison uses the same queries and passages. Both methods exclude the two unsupported questions from retrieval metrics.

| Method | Hit@1 | Hit@3 | Hit@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: |
| MiniLM + FAISS | 10/15 (66.7%) | 13/15 (86.7%) | 14/15 (93.3%) | 0.7689 |
| Keyword overlap | 14/15 (93.3%) | 15/15 (100%) | 15/15 (100%) | 0.9556 |

**Annotation correction.** The original Q15 label listed page 25. Inspection after the first run confirmed that page 14 also answers the question about non-critical support. With the original single-page labels the FAISS Hit@3 score was 12/15 (80%) and the keyword score was 15/15. Both methods now accept either page. The questions and model stayed fixed. These development results need confirmation on a separate set of questions and tenders.

## Where the system struggled

- **Q04, hardware bid security.** The question uses “bid security” and the amount on [page 23](https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf#page=23) appears under earnest money. The right passage was outside the top five vector results. Keyword search ranked it first. Increasing the context to five would still miss this reference.
- **Q14, technical Form B1.** A financial form on page 55 mentions the same period. The question explicitly asks for B1, so the matching text on [page 32](https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf#page=32) matters. The relevant passage ranked fifth. Another passage from the right page ranked second but lacked the required evidence.
- **Q01, mandatory turnover.** The first vector result was on page 16. The second result contained the answer on [page 17](https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf#page=17), chunk 38. This example illustrates why a top-three context can help.

## Reference answers and ranks

A lower rank means earlier retrieval. A miss means that none of the first five passages satisfied the reference.

| ID | Reference | Source page | MiniLM + FAISS rank | Keyword rank |
| --- | --- | --- | ---: | ---: |
| Q01 | PKR 100 million in any one of the last three years. Bank or audited statement as proof. | 17 | 2 | 3 |
| Q02 | Lot 1 software requires PKR 1,000,000. | 23 | 1 | 1 |
| Q03 | Lahore, Karachi and Islamabad. | 17 | 2 | 1 |
| Q04 | Lot 2 hardware requires PKR 2,000,000. | 23 | Miss | 1 |
| Q05 | At least three days of training. | 16 | 1 | 1 |
| Q06 | At least 70% in general and 100% in the conformity matrix. | 18 | 1 | 1 |
| Q07 | Both bids must be in English. | 22 | 1 | 1 |
| Q08 | The period is 60 calendar days from award. | 23 | 1 | 1 |
| Q09 | The NSHRDP technical lead and the lab coordinator. | 24 | 1 | 1 |
| Q10 | Through at least 2030. | 24 | 1 | 1 |
| Q11 | The performance guarantee is 10% of contract value. | 25 | 3 | 1 |
| Q12 | Written notice is due within 14 days after the event. | 25 | 1 | 1 |
| Q13 | At least three similar projects in the five-year window. | 15 | 1 | 1 |
| Q14 | 180 calendar days from the advertisement date. | 32 | 5 | 1 |
| Q15 | Non-critical issues require a response within 72 hours. | 25 or 14 | 1 | 1 |

## Gemini evaluation status

This report contains retrieval measurements only. The previously supplied Q01 answer was checked separately against its page, quote and amount. One example cannot establish a general accuracy rate. Live evaluation, the two abstention controls and human grading are described in [GUIDE.md](GUIDE.md).

The [question set](questions.py) and [reference run](reference_retrieval.json) give the input questions, ranked page and chunk IDs, scores and measurement settings. Timing depends on the computer. The source links open the public PDF.
