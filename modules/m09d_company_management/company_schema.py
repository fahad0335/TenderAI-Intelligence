"""Company facts. Financial years use the calendar year in which the fiscal year ends."""

import json
import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from modules.m07_eligibility_engine.company import Company as ReviewedCompany

Money = Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=4, allow_inf_nan=False)]
Count = Annotated[int, Field(ge=0, le=100_000_000, strict=True)]
Short = Annotated[str, Field(min_length=1, max_length=200)]
Currency = Annotated[str, Field(pattern="^[A-Z]{3}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_max_length=1500)


class FinancialYear(Record):
    year: int = Field(ge=1800, le=2200, strict=True)
    turnover: Money | None = None
    currency: Currency | None = None
    audited: bool | None = None
    proof: bool | None = None


class Project(Record):
    name: Short
    category: Short | None = None
    value: Money | None = None
    currency: Currency | None = None
    completed: date | None = None
    client: Short | None = None
    certificate: bool | None = None
    sector: Short | None = None


class Certification(Record):
    name: Short
    held: bool | None = None
    issued: date | None = None
    expires: date | None = None
    perpetual: bool | None = None

    @model_validator(mode="after")
    def check_dates(self):
        if self.expires and (self.perpetual or self.issued and self.issued > self.expires):
            raise ValueError("Inconsistent certificate dates.")
        return self


class Attribute(Record):
    name: Short
    value: Short | None = None
    unit: Short | None = None
    currency: Currency | None = None


class Profile(Record):
    name: str = Field(min_length=1, max_length=100)
    registration_number: Short | None = None
    registered: bool | None = None
    company_type: Short | None = None
    bidder_type: Literal["single", "consortium", "joint venture"] | None = None
    established: date | None = None
    category: Short | None = None
    industry: Short | None = None
    country: Short | None = None
    head_office: Short | None = None
    branches: str | None = None
    contact: Short | None = None
    website: Short | None = None
    currency: Currency | None = None
    last_financial_year: int | None = Field(None, ge=1800, le=2200)
    audited_statements: bool | None = None
    financial_resources: Money | None = None
    bank_statements: bool | None = None
    net_worth: Decimal | None = Field(None, max_digits=20, decimal_places=4, allow_inf_nan=False)
    bid_security: Money | None = None
    performance_guarantee: Money | None = None
    ntn: bool | None = None
    gst: bool | None = None
    secp: bool | None = None
    active_taxpayer: bool | None = None
    tax_compliant: bool | None = None
    blacklisted: bool | None = None
    declarations: bool | None = None
    affidavits: bool | None = None
    experience_years: Count | None = None
    government_experience: bool | None = None
    private_experience: bool | None = None
    completion_certificates: bool | None = None
    projects_complete: bool | None = None
    employees: Count | None = None
    engineers: Count | None = None
    technical_staff: Count | None = None
    expertise: str | None = None
    equipment: str | None = None
    manufacturer_authorization: bool | None = None
    distributor: bool | None = None
    partnerships: str | None = None
    pec: bool | None = None
    licenses: str | None = None
    finances: list[FinancialYear] = Field(default_factory=list, max_length=100)
    projects: list[Project] = Field(default_factory=list, max_length=500)
    certifications: list[Certification] = Field(default_factory=list, max_length=200)
    attributes: list[Attribute] = Field(default_factory=list, max_length=200)
    reviewed: ReviewedCompany | None = None

    @model_validator(mode="after")
    def consistent(self):
        if self.established and self.established > date.today():
            raise ValueError("Establishment cannot be in the future.")
        for items in (self.attributes, self.certifications, self.projects):
            if len({r.name.casefold() for r in items}) != len(items):
                raise ValueError("Use unique record names.")
        if len({f.year for f in self.finances}) != len(self.finances):
            raise ValueError("Duplicate financial year.")
        if any(
            re.search(r"password|secret|api[_ -]?key|token", a.name, re.I) for a in self.attributes
        ):
            raise ValueError("Do not store credentials.")
        return self

    @property
    def completeness(self):
        values = self.model_dump(exclude={"reviewed"}).values()
        return round(100 * sum(v is not None and v != [] and v != "" for v in values) / len(values))


def import_profile(data):
    if len(data) > 1_048_576:
        raise ValueError("Profile exceeds 1 MB.")
    try:
        obj = json.loads(data.decode("utf-8-sig"))
        if isinstance(obj, dict) and "lot" in obj:
            old = ReviewedCompany.model_validate(obj)
            return Profile(
                name=old.name,
                bidder_type=old.bidder_type,
                currency="PKR",
                reviewed=old,
                branches=", ".join(
                    city
                    for city in ("Lahore", "Karachi", "Islamabad")
                    if getattr(old, "office_" + city.lower())
                )
                or None,
            )
        return Profile.model_validate(obj)
    except (ValueError, TypeError, ValidationError, RecursionError):
        raise ValueError("Check the JSON fields, dates, amounts and unique record names.") from None
