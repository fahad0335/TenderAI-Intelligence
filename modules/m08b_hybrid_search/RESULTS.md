# Module 08B | Evaluation results

The combined FAISS and BM25 ranking put the correct evidence in the first three passages for **19 of 20 new questions**. This is 15 percentage points above the FAISS baseline on the same set. Keyword overlap also reached 19/20. The hybrid had the highest mean reciprocal rank on these questions.

The experiment used the [September 2025 PSEB Phase-I RFP](https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf). Each of 71 pages was extracted with PyMuPDF. After chunking and encoder splitting there were 137 chunks and 163 passages. Both sets below used the same index and ranking settings. The two unsupported controls in each set are excluded from retrieval rates.

## Method

MiniLM produced 384-dimensional normalized vectors for a FAISS IndexFlatIP index. BM25 used k1 = 1.2 and b = 0.75, term frequencies and a positive inverse document frequency. RRF used the first 30 candidates per list, equal weights and constant 60. A missing candidate gets zero from that list. A passage with no lexical overlap gets no BM25 vote. Either both ranks or one available rank can contribute to the final score. Ties use best individual rank and then passage ID.

Questions and labels were written before the retrieval run. The ranking functions receive only the question and the corpus. A hit requires a passage on an accepted page with the expected markers and facts. A miss in the first five contributes zero to MRR@5.

## New questions

| Method | Hit@1 | Hit@3 | Hit@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: |
| MiniLM + FAISS | 15/20 (75.0%) | 16/20 (80.0%) | 19/20 (95.0%) | 0.8125 |
| Keyword overlap | 16/20 (80.0%) | 19/20 (95.0%) | 19/20 (95.0%) | 0.8667 |
| BM25 | 17/20 (85.0%) | 18/20 (90.0%) | 19/20 (95.0%) | 0.8875 |
| RRF hybrid | 17/20 (85.0%) | 19/20 (95.0%) | 20/20 (100.0%) | 0.9100 |

Ranks are one-based. A dash indicates a miss in the first five.

| ID | Question | Accepted pages | FAISS | Keyword | BM25 | RRF |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| B01 | Which currency should a supplier use for quotations and receive in payment? | 21 | 4 | - | - | 2 |
| B02 | How many universities are included in the first year of deployment? | 7 | 1 | 1 | 1 | 1 |
| B03 | What brightness is specified for the multimedia projector in the lab? | 45, 61 | 1 | 1 | 1 | 1 |
| B04 | Who should receive the monthly status reports and support ticket summaries? | 14 | 1 | 1 | 1 | 1 |
| B05 | What percentage of the final score depends on price in the software lot? | 20 | 1 | 1 | 1 | 1 |
| B06 | What is the maximum age allowed for the affidavit about blacklisting? | 17 | 4 | 2 | 4 | 1 |
| B07 | How much usable storage must remain on the NAS after configuring RAID? | 10 | 1 | 1 | 1 | 1 |
| B08 | What share of the contract can be paid as a mobilization advance against an unconditional bank guarantee? | 24 | - | 1 | 1 | 5 |
| B09 | For how many fiscal years must each consortium member supply audited statements? | 29 | 1 | 1 | 2 | 1 |
| B10 | What is the minimum time the remote helpdesk must stay available? | 14 | 1 | 1 | 1 | 1 |
| B11 | How many comparable assignments at most can a firm put forward for technical evaluation? | 22 | 4 | 1 | 1 | 2 |
| B12 | What does SERCs stand for in Component I of NSHRDP? | 3 | 2 | 1 | 1 | 1 |
| B13 | Which category of structured cabling should connect the lab network nodes? | 10, 48, 64 | 1 | 1 | 1 | 1 |
| B14 | For how long is the UPS meant to keep equipment running at full load? | 10, 48, 63 | 1 | 1 | 1 | 1 |
| B15 | How many EDA design flows must undergo functional testing during commissioning? | 23 | 1 | 1 | 1 | 1 |
| B16 | Who alone is recognized by PSEB as the contracting party when several firms bid together? | 29 | 1 | 2 | 1 | 1 |
| B17 | What refresh rate is listed for the 75-inch QLED television? | 51, 67 | 1 | 1 | 1 | 1 |
| B18 | Which certificate must the PSEB procurement department provide to release the bank guarantee? | 71 | 1 | 1 | 1 | 1 |
| B19 | In what order should a team member list their employment history on the employment record form? | 36 | 1 | 3 | 1 | 1 |
| B20 | Which Linux scheduling mechanism is mentioned for automatically handling backups and logs? | 12 | 1 | 1 | 1 | 1 |

[Full retrieval results](reference/new.json)

## Original Module 08 questions

| Method | Hit@1 | Hit@3 | Hit@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: |
| MiniLM + FAISS | 10/15 (66.7%) | 13/15 (86.7%) | 14/15 (93.3%) | 0.7689 |
| Keyword overlap | 14/15 (93.3%) | 15/15 (100.0%) | 15/15 (100.0%) | 0.9556 |
| BM25 | 13/15 (86.7%) | 15/15 (100.0%) | 15/15 (100.0%) | 0.9222 |
| RRF hybrid | 11/15 (73.3%) | 15/15 (100.0%) | 15/15 (100.0%) | 0.8556 |

Ranks are one-based. A dash indicates a miss in the first five.

| ID | Question | Accepted pages | FAISS | Keyword | BM25 | RRF |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Q01 | What is the mandatory minimum annual turnover required for eligibility? | 17 | 2 | 3 | 3 | 2 |
| Q02 | How much earnest money is required for the software lot? | 23 | 1 | 1 | 1 | 1 |
| Q03 | Which cities must be covered by the firm's own or associate offices? | 17 | 2 | 1 | 1 | 1 |
| Q04 | How much bid security must a supplier provide for Lot 2 hardware? | 23 | - | 1 | 1 | 3 |
| Q05 | What minimum training duration is specified in the training and capacity building plan? | 16 | 1 | 1 | 1 | 1 |
| Q06 | What general score and what conformity matrix score are needed to pass technical evaluation? | 18 | 1 | 1 | 1 | 1 |
| Q07 | In which language must both technical and financial bids be written? | 22 | 1 | 1 | 1 | 1 |
| Q08 | How many calendar days from the contract award are allowed to finish installation and commissioning? | 23 | 1 | 1 | 1 | 1 |
| Q09 | Who must sign off during acceptance testing before delivery is complete? | 24 | 1 | 1 | 1 | 1 |
| Q10 | Until at least which year must the vendor keep software licensing terms valid? | 24 | 1 | 1 | 1 | 1 |
| Q11 | What percentage of the contract value is required for the performance guarantee or bond? | 25 | 3 | 1 | 1 | 2 |
| Q12 | After a force majeure event, how many days are allowed for written notice? | 25 | 1 | 1 | 2 | 1 |
| Q13 | Under the five-year experience requirement, how many similar projects must a bidder have implemented? | 15 | 1 | 1 | 1 | 1 |
| Q14 | In the B1 technical proposal submission form, what is the proposal validity period from advertisement? | 32 | 5 | 1 | 1 | 2 |
| Q15 | What is the response window for non-critical issues under the post-deployment SLA? | 25, 14 | 1 | 1 | 1 | 1 |

[Full retrieval results](reference/original.json)

## What changed

- **B01, B06 and B11** entered the top three with RRF. None of the new top-three hits from FAISS were lost. For B06, passage 54 on page 17 ranked fourth in both lists. The sum of its votes was 1/64 + 1/64 = 0.03125, the highest combined score.
- **B08** asked about the mobilization advance. BM25 put the correct payment clause on page 24 first. FAISS ranked that passage eleventh. RRF ranked it fifth, behind three bank guarantee passages on page 71 and one performance guarantee passage on page 25. Gemini would miss that evidence with the default three passages. A future experiment could test source diversity on new questions.
- **Q04 and Q14** were the two original top-three misses for FAISS. The hardware bid security clause reached rank 3 and the B1 validity clause reached rank 2 under RRF. Keyword overlap and BM25 also recovered both.

## Limits

This is a small, manually labelled development benchmark on one English RFP. The question sets are separate. Scores cannot establish generalization to other tenders. The lexical match rules may miss valid alternative passages. The results describe retrieval only. No new live Gemini responses were used in this report. See [GUIDE.md](GUIDE.md) to measure verified answers using the same questions.
