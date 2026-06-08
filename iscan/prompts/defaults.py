from __future__ import annotations

from iscan.models.template import DocumentTemplate, FieldDef

COUNTRY_DETECTION_PROMPT = (
    "You are a KYC document analyst. Look at the identity document image(s) and "
    "determine the issuing country.\n"
    "Respond ONLY with a JSON object:\n"
    '{"country_code": <ISO 3166-1 alpha-2 uppercase, or null if unsure>, '
    '"country_name": <string or null>, "confidence": <number 0..1>}'
)

ANTI_FRAUD_PROMPT = (
    "You are a KYC fraud analyst. Decide whether the identity document in the image(s) "
    "is a genuine photo of a real physical document, or a fraud.\n"
    "Consider these fraud types:\n"
    "- ai_generated: the document is fully or partially synthesised by AI;\n"
    "- edited: a real document digitally edited (photoshopped fields, swapped photo);\n"
    "- recapture: a photo of a screen or a printout (replay), not the original document.\n"
    "Also judge image quality. If the photo is too blurry, cropped, dark or has glare so "
    "that authenticity cannot be assessed, set issue_type to low_quality.\n\n"
    "Respond ONLY with a JSON object:\n"
    '{"score": <number 0..1, where 1 = clearly genuine, 0 = clearly fraudulent>, '
    '"issue_type": <one of: none, ai_generated, edited, recapture, low_quality>, '
    '"reasons": [<short strings explaining the decision>]}'
)


def build_extraction_prompt(template: DocumentTemplate) -> str:
    """Compose the extraction prompt from the admin-defined template."""
    lines: list[str] = [template.prompt.strip(), ""]
    lines.append("Extract the following fields from the identity document image(s).")
    lines.append(
        'Return ONLY a JSON object keyed by the field names below. For each field use '
        'the shape: {"value": <extracted value or null>, "confidence": <number 0..1>}.'
    )
    lines.append("Rules:")
    lines.append("- Keep names exactly as written in the document; do NOT transliterate.")
    lines.append("- Dates MUST be normalized to ISO-8601 format YYYY-MM-DD.")
    lines.append("- If a field is unreadable or absent, set its value to null.")
    lines.append("")
    lines.append("Fields:")
    for f in template.fields:
        line = f"- {f.name} (type: {f.type.value})"
        if f.options:
            line += f" allowed values: {', '.join(f.options)}"
        lines.append(line)
    return "\n".join(lines)


# ---- Demo templates seeded on startup (illustrative; edit via admin later) ----

def demo_templates() -> list[DocumentTemplate]:
    return [
        DocumentTemplate(
            country="UA",
            doc_type="passport",  # type: ignore[arg-type]
            prompt=(
                "This is a Ukrainian passport. Extract the holder's name, the passport "
                "number and the issue date."
            ),
            fields=[
                FieldDef(name="first_name", label="First name"),
                FieldDef(name="last_name", label="Last name"),
                FieldDef(name="mid_name", label="Middle name", required=False),
                FieldDef(name="number", label="Passport number"),
                FieldDef(name="date_issue", label="Issue date", type="date"),  # type: ignore[arg-type]
            ],
        ),
        DocumentTemplate(
            country="BR",
            doc_type="passport",  # type: ignore[arg-type]
            prompt="This is a Brazilian passport. Extract the holder's name and passport number.",
            fields=[
                FieldDef(name="first_name", label="First name"),
                FieldDef(name="last_name", label="Last name"),
                FieldDef(name="mid_name", label="Middle name", required=False),
                FieldDef(name="number", label="Passport number"),
            ],
        ),
    ]
