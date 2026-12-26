"""Untrusted model output and locally verified clauses are different types."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

VERSION = "09c.1"
Kind = Literal[
    "eligibility",
    "technical_scoring",
    "financial_evaluation",
    "optional",
    "execution",
    "post_award",
    "instruction",
    "submission",
]
Operator = Literal[
    ">", ">=", "<", "<=", "=", "between", "available", "valid", "contains", "qualitative", "unknown"
]


class Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, strict=True, str_max_length=1500
    )


class Citation(Model):
    page: int = Field(ge=1)
    chunk: int = Field(ge=1)
    quote: str = Field(min_length=5)


class Requirement(Model):
    title: str = Field(min_length=1, max_length=180)
    category: str
    kind: Kind
    mandatory: bool
    company_field: str
    operator: Operator
    required_value: str
    sources: list[Citation] = Field(min_length=1, max_length=12)
    unit: str = ""
    currency: str = ""
    upper: str = ""
    time_period: str = ""
    years: int | None = Field(None, ge=1, le=100)
    end_year: int | None = Field(None, ge=1800, le=2200)
    aggregation: Literal["single", "average", "any_one_year", "consecutive", "total"] = "single"
    as_of: str = ""
    match: str = ""
    base_amount: str = ""
    required_evidence: list[str] = Field(default_factory=list)
    applicable_lot: str = ""
    condition_field: str = ""
    condition_value: str = ""
    group: str = ""
    logic: Literal["AND", "OR"] = "AND"
    uncertain: bool = False


class Checked(Requirement):
    sources: list[Citation] = Field(max_length=12)
    requirement_id: str = ""
    validation_status: Literal["verified", "review", "conflict"] = "review"
    issue: str = ""
    related_pages: list[int] = Field(default_factory=list)


class Extraction(Model):
    complete: bool
    chunks_read: list[int]
    requirements: list[Requirement] = Field(max_length=120)
    title: str = ""
    organization: str = ""
    lots: list[str] = Field(default_factory=list, max_length=100)


class Interpretation(Model):
    status: Literal["PASS", "FAIL", "REVIEW"]
    company_quote: str
    clause_quote: str
    explanation: str = Field(max_length=400)
