"""
PydanticAI-powered entity and relationship extraction engine for KNOT.
Takes raw text, calls Groq LLM, validates against Pydantic schemas,
and auto-retries when required fields are missing.
"""
import os
import json
import re
from typing import Optional
from dotenv import load_dotenv
from groq import Groq
from schemas import Entity, Relationship, ExtractionResult, EntityLabel

load_dotenv()

_groq_client: Optional[Groq] = None


def get_groq_client() -> Groq:
    global _groq_client
    if _groq_client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY must be set in .env")
        _groq_client = Groq(api_key=api_key)
    return _groq_client


EXTRACTION_SYSTEM_PROMPT = """You are a precise entity and relationship extraction engine. 
Your job is to extract structured information from unstructured text.

You MUST output valid JSON matching this exact schema:

{
  "entities": [
    {
      "entity_id": "unique_snake_case_id",
      "label": "Person|Company|Project|Technology|Skill|Location|Department|Date|Event|Document|Issue|Other",
      "name": "Human Readable Name",
      "source_citation": "MANDATORY: exact quote from the text that proves this entity exists",
      "properties": {"key": "value"}
    }
  ],
  "relationships": [
    {
      "source_entity_id": "entity_id_of_source",
      "target_entity_id": "entity_id_of_target",
      "relation_type": "UPPER_SNAKE_CASE_RELATION",
      "evidence": "MANDATORY: exact quote proving this relationship",
      "properties": {}
    }
  ],
  "summary": "Brief description of what was extracted"
}

CRITICAL RULES:
1. source_citation for entities MUST be a direct quote from the text. NEVER leave it empty.
2. evidence for relationships MUST be a direct quote from the text. NEVER leave it empty.
3. entity_id must be unique, lowercase, snake_case (e.g., "john_doe", "project_alpha")
4. relation_type must be UPPER_SNAKE_CASE (e.g., "WORKS_ON", "MANAGES", "LOCATED_IN")
5. Extract ALL meaningful entities and relationships, not just the obvious ones.
6. label must be one of: Person, Company, Project, Technology, Skill, Location, Department, Date, Event, Document, Issue, Other
7. Output ONLY the JSON object. No markdown, no explanation, no code blocks.
"""

RETRY_PROMPT = """Your previous extraction had validation errors:
{errors}

Please fix these issues and re-extract. Remember:
- source_citation MUST be a non-empty direct quote from the text
- evidence MUST be a non-empty direct quote from the text
- entity_id must be unique snake_case
- label must be one of: Person, Company, Project, Technology, Skill, Location, Department, Date, Event, Document, Issue, Other

Original text:
{text}

Output ONLY the corrected JSON object."""


def extract_entities_and_relationships(
    text: str,
    max_retries: int = 2
) -> ExtractionResult:
    """
    Extract entities and relationships from text using Groq LLM.
    Validates against Pydantic schemas and auto-retries on failure.
    """
    if not text or len(text.strip()) < 10:
        return ExtractionResult(
            entities=[],
            relationships=[],
            summary="Text too short for extraction"
        )

    # Truncate very long texts to stay within context limits
    max_chars = 12000
    truncated = text[:max_chars] if len(text) > max_chars else text

    client = get_groq_client()
    model = os.getenv("LLM_MODEL", "groq/llama-3.3-70b-versatile")
    # Strip the "groq/" prefix if present for the Groq client
    model_name = model.replace("groq/", "")

    messages = [
        {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
        {"role": "user", "content": f"Extract all entities and relationships from the following text:\n\n{truncated}"}
    ]

    for attempt in range(max_retries + 1):
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=0.1,
                max_tokens=4096
            )

            raw_output = response.choices[0].message.content.strip()

            # Try to parse JSON from the response
            result = _parse_extraction_response(raw_output)

            # Validate with Pydantic
            validated = _validate_extraction(result)

            if validated:
                return validated

            # If validation failed, retry with error info
            errors = _get_validation_errors(result)
            if attempt < max_retries:
                messages = [
                    {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                    {"role": "user", "content": RETRY_PROMPT.format(errors=errors, text=truncated[:6000])}
                ]
                continue

            # Last attempt: return what we have, even if partially invalid
            return _partial_extraction(result)

        except Exception as e:
            if attempt < max_retries:
                continue
            return ExtractionResult(
                entities=[],
                relationships=[],
                summary=f"Extraction failed after {max_retries + 1} attempts: {str(e)}"
            )

    return ExtractionResult(entities=[], relationships=[], summary="Extraction failed")


def _parse_extraction_response(raw: str) -> dict:
    """Parse JSON from LLM response, handling markdown code blocks."""
    # Remove markdown code blocks if present
    cleaned = raw
    if "```json" in cleaned:
        cleaned = cleaned.split("```json", 1)[1]
        if "```" in cleaned:
            cleaned = cleaned.rsplit("```", 1)[0]
    elif "```" in cleaned:
        cleaned = cleaned.split("```", 1)[1]
        if "```" in cleaned:
            cleaned = cleaned.rsplit("```", 1)[0]

    cleaned = cleaned.strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Try to find JSON object in the response
        match = re.search(r'\{[\s\S]*\}', cleaned)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        return {"entities": [], "relationships": [], "summary": "Failed to parse JSON response"}


def _validate_extraction(data: dict) -> Optional[ExtractionResult]:
    """Validate extraction data against Pydantic models."""
    try:
        entities = []
        for e in data.get("entities", []):
            # Ensure source_citation is not empty
            if not e.get("source_citation", "").strip():
                return None

            # Normalize label
            label = e.get("label", "Other")
            try:
                label = EntityLabel(label)
            except ValueError:
                label = EntityLabel.OTHER

            entities.append(Entity(
                entity_id=e["entity_id"],
                label=label,
                name=e["name"],
                source_citation=e["source_citation"],
                properties=e.get("properties", {})
            ))

        relationships = []
        for r in data.get("relationships", []):
            if not r.get("evidence", "").strip():
                return None

            relationships.append(Relationship(
                source_entity_id=r["source_entity_id"],
                target_entity_id=r["target_entity_id"],
                relation_type=r["relation_type"],
                evidence=r["evidence"],
                properties=r.get("properties", {})
            ))

        return ExtractionResult(
            entities=entities,
            relationships=relationships,
            summary=data.get("summary", f"Extracted {len(entities)} entities and {len(relationships)} relationships")
        )

    except Exception:
        return None


def _get_validation_errors(data: dict) -> str:
    """Identify validation issues in the extraction data."""
    errors = []
    for i, e in enumerate(data.get("entities", [])):
        if not e.get("source_citation", "").strip():
            errors.append(f"Entity '{e.get('name', f'#{i}')}' is missing source_citation")
        if not e.get("entity_id", "").strip():
            errors.append(f"Entity '{e.get('name', f'#{i}')}' is missing entity_id")

    for i, r in enumerate(data.get("relationships", [])):
        if not r.get("evidence", "").strip():
            errors.append(f"Relationship #{i} ({r.get('source_entity_id', '?')} -> {r.get('target_entity_id', '?')}) is missing evidence")

    return "; ".join(errors) if errors else "Unknown validation error"


def _partial_extraction(data: dict) -> ExtractionResult:
    """Create a partial extraction result, skipping invalid entries."""
    entities = []
    for e in data.get("entities", []):
        try:
            label = e.get("label", "Other")
            try:
                label = EntityLabel(label)
            except ValueError:
                label = EntityLabel.OTHER

            entities.append(Entity(
                entity_id=e.get("entity_id", f"unknown_{len(entities)}"),
                label=label,
                name=e.get("name", "Unknown"),
                source_citation=e.get("source_citation", "[no citation available]"),
                properties=e.get("properties", {})
            ))
        except Exception:
            continue

    relationships = []
    for r in data.get("relationships", []):
        try:
            relationships.append(Relationship(
                source_entity_id=r["source_entity_id"],
                target_entity_id=r["target_entity_id"],
                relation_type=r.get("relation_type", "RELATED_TO"),
                evidence=r.get("evidence", "[no evidence available]"),
                properties=r.get("properties", {})
            ))
        except Exception:
            continue

    return ExtractionResult(
        entities=entities,
        relationships=relationships,
        summary=data.get("summary", f"Partially extracted {len(entities)} entities and {len(relationships)} relationships")
    )
