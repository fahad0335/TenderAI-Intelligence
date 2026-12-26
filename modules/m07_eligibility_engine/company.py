"""User-supplied declarations. Unknown facts remain None instead of becoming zero."""
from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, model_validator
from typing import Literal


class ProfileData(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class FinancialYear(ProfileData):
    turnover_pkr: NonNegativeInt | None = None
    proof: bool | None = None  # Bank statement or audited statement for THIS year.


class Company(ProfileData):
    name: str = Field(min_length=1, max_length=100)
    lot: Literal["software", "hardware"]
    bidder_type: Literal["single", "consortium"]
    # Exactly three consecutive reporting years relative to this tender.
    # Use null for a missing year. Do not repeat a year.
    years: list[FinancialYear | None] = Field(
        default_factory=lambda: [None, None, None], min_length=3, max_length=3
    )
    projects_5y: NonNegativeInt | None = None
    projects_3y: NonNegativeInt | None = None
    experience_evidence: bool | None = None
    registration_proof: bool | None = None
    ntn_proof: bool | None = None
    gst_certificate: bool | None = None
    gst_statement_5y: bool | None = None
    office_lahore: bool | None = None
    office_karachi: bool | None = None
    office_islamabad: bool | None = None
    authorization_required: bool | None = None
    authorization_proof: bool | None = None
    standing_affidavit: bool | None = None
    tax_affidavit: bool | None = None
    all_lot_items_quoted: bool | None = None
    technical_epads_separate: bool | None = None
    financial_epads_separate: bool | None = None
    signed_stamped_checklist: bool | None = None
    delivery_undertaking: bool | None = None
    security_pkr: NonNegativeInt | None = None
    security_paperwork: bool | None = None

    @model_validator(mode="after")
    def validate_project_counts(self):
        if self.projects_3y is not None and self.projects_5y is not None:
            if self.projects_3y > self.projects_5y:
                raise ValueError("The three-year count cannot exceed the five-year count.")
        return self
