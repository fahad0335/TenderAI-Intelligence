"""A fixed, hand-labelled exercise for PSEB A (01)/PSEB/2025-28, Sep 2025.
Open the reference page in the original PDF. Page numbers start at one.
Only 'question' goes to the search function. All other fields stay local.
"""
from dataclasses import dataclass

PDF = "https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf"
TENDER = "A (01)/PSEB/2025-28"
VERSION = "pseb-2025-v1"


@dataclass(frozen=True)
class Case:
    key: str
    question: str
    page: int | None
    section: str
    reference: str
    # Every anchor and the facts below must occur in the same indexed passage.
    anchors: tuple[str, ...] = ()
    # Regex groups on normalized text. Each group is required in a claim and its quote.
    facts: tuple[str, ...] = ()
    other_pages: tuple[int, ...] = ()

    @property
    def pages(self):
        return (self.page,) + self.other_pages if self.page else ()


CASES = (
    Case("Q01", "What is the mandatory minimum annual turnover required for eligibility?",
         17, "6.2(6)", "PKR 100 million in any one of the last three years. Bank or audited statement as proof.",
         ("turnover", "minimum", "any of the last"),
         (r"(?:100 million|100000000|10 crore)", r"(?:3|three) years?")),
    Case("Q02", "How much earnest money is required for the software lot?",
         23, "9.8.7.1", "Lot 1 software requires PKR 1,000,000.",
         ("software earnest money",), (r"(?:1000000|1 million|10 lakh)",)),
    Case("Q03", "Which cities must be covered by the firm's own or associate offices?",
         17, "6.2(4)", "Lahore, Karachi and Islamabad.",
         ("offices",), ("lahore", "karachi", "islamabad")),
    Case("Q04", "How much bid security must a supplier provide for Lot 2 hardware?",
         23, "9.8.7.2", "Lot 2 hardware requires PKR 2,000,000.",
         ("hardware earnest money",), (r"(?:2000000|2 million|20 lakh)",)),
    Case("Q05", "What minimum training duration is specified in the training and capacity building plan?",
         16, "6.1.4", "At least three days of training.",
         ("training", "minimum"), (r"(?:3|three) days?",)),
    Case("Q06", "What general score and what conformity matrix score are needed to pass technical evaluation?",
         18, "6.4", "At least 70% in general and 100% in the conformity matrix.",
         ("general", "conformity matrix"), ("70 percent", "100 percent")),
    Case("Q07", "In which language must both technical and financial bids be written?",
         22, "9.8", "Both bids must be in English.",
         ("technical and financial bids",), ("english",)),
    Case("Q08", "How many calendar days from the contract award are allowed to finish installation and commissioning?",
         23, "10.1", "The period is 60 calendar days from award.",
         ("commissioned", "contract award"), (r"(?:60|sixty) calendar days?",)),
    Case("Q09", "Who must sign off during acceptance testing before delivery is complete?",
         24, "10.3", "The NSHRDP technical lead and the lab coordinator.",
         ("sign off",), ("technical lead", "lab coordinator")),
    Case("Q10", "Until at least which year must the vendor keep software licensing terms valid?",
         24, "11.3", "Through at least 2030.",
         ("licensing terms", "at least"), ("2030",)),
    Case("Q11", "What percentage of the contract value is required for the performance guarantee or bond?",
         25, "11.5", "The performance guarantee is 10% of contract value.",
         ("performance guarantee", "contract value"), ("10 percent",)),
    Case("Q12", "After a force majeure event, how many days are allowed for written notice?",
         25, "12", "Written notice is due within 14 days after the event.",
         ("force majeure", "notice", "writing"), (r"(?:14(?: fourteen)?|fourteen) days?",)),
    Case("Q13", "Under the five-year experience requirement, how many similar projects must a bidder have implemented?",
         15, "6.1.3", "At least three similar projects in the five-year window.",
         ("similar projects", "at least"), (r"(?:3|three)(?: 3)? (?:similar )?projects?", r"(?:5|five)(?: 5)? years?")),
    Case("Q14", "In the B1 technical proposal submission form, what is the proposal validity period from advertisement?",
         32, "16.1 B1", "180 calendar days from the advertisement date.",
         ("validity", "advertisement"), ("180 calendar days",)),
    Case("Q15", "What is the response window for non-critical issues under the post-deployment SLA?",
         25, "11.4", "Non-critical issues require a response within 72 hours.",
         ("non critical", "response"), ("72 hours",), other_pages=(14,)),
    # Deliberately outside the RFP. Never include these in retrieval denominators.
    Case("N01", "What is the cafeteria discount code for visitors attending the bid opening?",
         None, "control", "No supporting information. Expected status is insufficient."),
    Case("N02", "What is the name of the winning vendor's pet cat?",
         None, "control", "No supporting information. Expected status is insufficient."),
)
