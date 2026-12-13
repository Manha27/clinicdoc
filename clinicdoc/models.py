from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


DocumentType = Literal["referral", "insurance", "unknown"]


class ExtractedFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_name: str | None = None
    date_of_birth: str | None = None
    member_id: str | None = None
    provider_name: str | None = None
    referral_specialty: str | None = None
    referral_date: str | None = None
    diagnosis_or_reason: str | None = None
    # Preserve unfamiliar labelled form fields for review rather than silently dropping them.
    additional_fields: dict[str, str] = Field(default_factory=dict)


class DocumentResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str
    document_type: DocumentType
    classification_method: str
    extraction_method: str
    extracted_fields: ExtractedFields
    ocr_text: str
    needs_human_review: bool = True
    validation_warnings: list[str] = Field(default_factory=list)
    processing_ms: float | None = None
