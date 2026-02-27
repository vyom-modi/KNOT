"""
Pydantic schemas for KNOT.
Defines all data models for entities, relationships, projects, messages, and API contracts.
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


# --- Entity Types ---
class EntityLabel(str, Enum):
    PERSON = "Person"
    COMPANY = "Company"
    PROJECT = "Project"
    TECHNOLOGY = "Technology"
    SKILL = "Skill"
    LOCATION = "Location"
    DEPARTMENT = "Department"
    DATE = "Date"
    EVENT = "Event"
    DOCUMENT = "Document"
    ISSUE = "Issue"
    OTHER = "Other"


# --- Core Domain Models ---
class Entity(BaseModel):
    """An extracted entity from a document."""
    entity_id: str = Field(description="A unique snake_case identifier, e.g. 'john_doe' or 'project_alpha'")
    label: EntityLabel = Field(description="The type/category of this entity")
    name: str = Field(description="Human-readable name of the entity")
    source_citation: str = Field(
        description="MANDATORY: The exact quote or reference from the source document. Must not be empty."
    )
    properties: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional properties as key-value pairs, e.g. {'role': 'Engineer', 'team': 'Backend'}"
    )


class Relationship(BaseModel):
    """A relationship between two entities."""
    source_entity_id: str = Field(description="The entity_id of the source entity")
    target_entity_id: str = Field(description="The entity_id of the target entity")
    relation_type: str = Field(description="The type of relationship in UPPER_SNAKE_CASE, e.g. 'WORKS_ON', 'MANAGES', 'LOCATED_IN'")
    evidence: str = Field(
        description="MANDATORY: A direct quote or reference that proves this relationship exists."
    )
    properties: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional properties for this relationship"
    )


class ExtractionResult(BaseModel):
    """The complete result of entity/relationship extraction from a document."""
    entities: List[Entity] = Field(default_factory=list)
    relationships: List[Relationship] = Field(default_factory=list)
    summary: str = Field(default="", description="Brief summary of what was extracted")


# --- Project Models ---
class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="")


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str
    created_at: str


# --- Message Models ---
class MessageCreate(BaseModel):
    content: str = Field(min_length=1)


class MessageResponse(BaseModel):
    id: str
    project_id: str
    role: str
    content: str
    code: str = ""
    grounding: List[str] = Field(default_factory=list)
    created_at: str


# --- Query Models ---
class QueryRequest(BaseModel):
    query: str = Field(min_length=1)


class QueryResponse(BaseModel):
    answer: str
    code_executed: str = ""
    grounding_nodes: List[str] = Field(default_factory=list)


# --- Graph Data Models (for frontend visualization) ---
class GraphNode(BaseModel):
    id: str
    group: int = 1
    label: str
    val: int = 10


class GraphLink(BaseModel):
    source: str
    target: str
    label: str


class GraphData(BaseModel):
    nodes: List[GraphNode] = Field(default_factory=list)
    links: List[GraphLink] = Field(default_factory=list)


# --- Upload Response ---
class UploadResponse(BaseModel):
    document_id: str
    filename: str
    entities_extracted: int
    relationships_extracted: int
    summary: str
    graph_data: GraphData
