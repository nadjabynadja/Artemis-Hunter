"""Pydantic models and Kuzu schema definitions for the Artemis Hunter ontology."""

from datetime import datetime
from datetime import date as date_type
from enum import Enum
from typing import Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# --- Enums ---


class SensitivityTag(str, Enum):
    UNCLASSIFIED = "UNCLASSIFIED"
    SENSITIVE = "SENSITIVE"
    RESTRICTED = "RESTRICTED"


class RelationshipType(str, Enum):
    MEMBER_OF = "MEMBER_OF"
    AFFILIATED_WITH = "AFFILIATED_WITH"
    LOCATED_AT = "LOCATED_AT"
    PARTICIPATED_IN = "PARTICIPATED_IN"
    MENTIONED_IN = "MENTIONED_IN"
    ASSOCIATED_WITH = "ASSOCIATED_WITH"
    CONTROLS = "CONTROLS"
    OCCURRED_AT = "OCCURRED_AT"
    CONNECTED_TO = "CONNECTED_TO"


# --- Entity Node Models ---


class EntityBase(BaseModel):
    """Base fields shared by all entity types."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    notes: str = ""
    sensitivity_tag: SensitivityTag = SensitivityTag.UNCLASSIFIED
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class Person(EntityBase):
    name: str
    aliases: list[str] = Field(default_factory=list)
    nationality: str = ""
    date_of_birth: Optional[date_type] = None


class Organization(EntityBase):
    name: str
    aliases: list[str] = Field(default_factory=list)
    org_type: str = ""
    country: str = ""
    founding_date: Optional[date_type] = None


class Location(EntityBase):
    name: str
    coordinates: Optional[str] = None  # "lat,lon"
    location_type: str = ""
    country: str = ""


class Event(EntityBase):
    name: str
    event_type: str = ""
    date: Optional[date_type] = None
    description: str = ""


class Document(EntityBase):
    title: str
    source_url: str = ""
    ingested_at: datetime = Field(default_factory=datetime.utcnow)
    raw_text: str = ""
    summary: str = ""


class Infrastructure(EntityBase):
    name: str
    infra_type: str = ""
    ip_address: str = ""
    domain: str = ""


class Financial(EntityBase):
    entity_name: str
    account_type: str = ""
    amount: Optional[float] = None
    currency: str = ""
    date: Optional[date_type] = None


# --- Extraction Output Models ---


class ExtractedEntity(BaseModel):
    """Output from the NER pipeline."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    name: str
    entity_type: str  # Person, Organization, Location, etc.
    confidence: float = Field(ge=0.0, le=1.0)
    source_text: str = ""
    source_document_id: str = ""
    extracted_at: datetime = Field(default_factory=datetime.utcnow)
    attributes: dict = Field(default_factory=dict)


class ExtractedRelationship(BaseModel):
    """Output from the relationship extraction pipeline."""

    source_entity_id: str
    target_entity_id: str
    relationship_type: RelationshipType
    confidence_score: float = Field(ge=0.0, le=1.0)
    source_document_id: str = ""
    extracted_at: datetime = Field(default_factory=datetime.utcnow)


# --- Kuzu Schema DDL ---

ENTITY_TYPE_TO_MODEL: dict[str, type[EntityBase]] = {
    "Person": Person,
    "Organization": Organization,
    "Location": Location,
    "Event": Event,
    "Document": Document,
    "Infrastructure": Infrastructure,
    "Financial": Financial,
}

KUZU_NODE_TABLES: list[str] = [
    """
    CREATE NODE TABLE IF NOT EXISTS Person (
        id STRING,
        name STRING,
        aliases STRING[],
        nationality STRING,
        date_of_birth DATE,
        notes STRING,
        sensitivity_tag STRING,
        created_at TIMESTAMP,
        updated_at TIMESTAMP,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Organization (
        id STRING,
        name STRING,
        aliases STRING[],
        org_type STRING,
        country STRING,
        founding_date DATE,
        notes STRING,
        sensitivity_tag STRING,
        created_at TIMESTAMP,
        updated_at TIMESTAMP,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Location (
        id STRING,
        name STRING,
        coordinates STRING,
        location_type STRING,
        country STRING,
        notes STRING,
        sensitivity_tag STRING,
        created_at TIMESTAMP,
        updated_at TIMESTAMP,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Event (
        id STRING,
        name STRING,
        event_type STRING,
        date DATE,
        description STRING,
        notes STRING,
        sensitivity_tag STRING,
        created_at TIMESTAMP,
        updated_at TIMESTAMP,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Document (
        id STRING,
        title STRING,
        source_url STRING,
        ingested_at TIMESTAMP,
        raw_text STRING,
        summary STRING,
        sensitivity_tag STRING,
        created_at TIMESTAMP,
        updated_at TIMESTAMP,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Infrastructure (
        id STRING,
        name STRING,
        infra_type STRING,
        ip_address STRING,
        domain STRING,
        notes STRING,
        sensitivity_tag STRING,
        created_at TIMESTAMP,
        updated_at TIMESTAMP,
        PRIMARY KEY (id)
    )
    """,
    """
    CREATE NODE TABLE IF NOT EXISTS Financial (
        id STRING,
        entity_name STRING,
        account_type STRING,
        amount DOUBLE,
        currency STRING,
        date DATE,
        notes STRING,
        sensitivity_tag STRING,
        created_at TIMESTAMP,
        updated_at TIMESTAMP,
        PRIMARY KEY (id)
    )
    """,
]

# All node table names for relationship definitions
_ALL_NODES = [
    "Person", "Organization", "Location", "Event",
    "Document", "Infrastructure", "Financial",
]

KUZU_REL_TABLES: list[str] = [
    """
    CREATE REL TABLE IF NOT EXISTS MEMBER_OF (
        FROM Person TO Organization,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS AFFILIATED_WITH (
        FROM Person TO Organization,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS AFFILIATED_WITH_ORG (
        FROM Organization TO Organization,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS LOCATED_AT_PERSON (
        FROM Person TO Location,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS LOCATED_AT_ORG (
        FROM Organization TO Location,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS LOCATED_AT_EVENT (
        FROM Event TO Location,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS PARTICIPATED_IN_PERSON (
        FROM Person TO Event,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS PARTICIPATED_IN_ORG (
        FROM Organization TO Event,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS MENTIONED_IN_PERSON (
        FROM Person TO Document,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS MENTIONED_IN_ORG (
        FROM Organization TO Document,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS MENTIONED_IN_LOCATION (
        FROM Location TO Document,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS MENTIONED_IN_EVENT (
        FROM Event TO Document,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS MENTIONED_IN_INFRA (
        FROM Infrastructure TO Document,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS MENTIONED_IN_FINANCIAL (
        FROM Financial TO Document,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS CONTROLS_PERSON_INFRA (
        FROM Person TO Infrastructure,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS CONTROLS_PERSON_FIN (
        FROM Person TO Financial,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS CONTROLS_ORG_INFRA (
        FROM Organization TO Infrastructure,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS CONTROLS_ORG_FIN (
        FROM Organization TO Financial,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS OCCURRED_AT (
        FROM Event TO Location,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS CONNECTED_TO (
        FROM Infrastructure TO Infrastructure,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS ASSOCIATED_WITH_PERSON_PERSON (
        FROM Person TO Person,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS ASSOCIATED_WITH_PERSON_ORG (
        FROM Person TO Organization,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
    """
    CREATE REL TABLE IF NOT EXISTS ASSOCIATED_WITH_ORG_ORG (
        FROM Organization TO Organization,
        confidence_score DOUBLE,
        source_document_id STRING,
        extracted_at TIMESTAMP
    )
    """,
]

# Maps (relationship_type, source_type, target_type) -> Kuzu rel table name
RELATIONSHIP_TABLE_MAP: dict[tuple[str, str, str], str] = {
    ("MEMBER_OF", "Person", "Organization"): "MEMBER_OF",
    ("AFFILIATED_WITH", "Person", "Organization"): "AFFILIATED_WITH",
    ("AFFILIATED_WITH", "Organization", "Organization"): "AFFILIATED_WITH_ORG",
    ("LOCATED_AT", "Person", "Location"): "LOCATED_AT_PERSON",
    ("LOCATED_AT", "Organization", "Location"): "LOCATED_AT_ORG",
    ("LOCATED_AT", "Event", "Location"): "LOCATED_AT_EVENT",
    ("PARTICIPATED_IN", "Person", "Event"): "PARTICIPATED_IN_PERSON",
    ("PARTICIPATED_IN", "Organization", "Event"): "PARTICIPATED_IN_ORG",
    ("MENTIONED_IN", "Person", "Document"): "MENTIONED_IN_PERSON",
    ("MENTIONED_IN", "Organization", "Document"): "MENTIONED_IN_ORG",
    ("MENTIONED_IN", "Location", "Document"): "MENTIONED_IN_LOCATION",
    ("MENTIONED_IN", "Event", "Document"): "MENTIONED_IN_EVENT",
    ("MENTIONED_IN", "Infrastructure", "Document"): "MENTIONED_IN_INFRA",
    ("MENTIONED_IN", "Financial", "Document"): "MENTIONED_IN_FINANCIAL",
    ("CONTROLS", "Person", "Infrastructure"): "CONTROLS_PERSON_INFRA",
    ("CONTROLS", "Person", "Financial"): "CONTROLS_PERSON_FIN",
    ("CONTROLS", "Organization", "Infrastructure"): "CONTROLS_ORG_INFRA",
    ("CONTROLS", "Organization", "Financial"): "CONTROLS_ORG_FIN",
    ("OCCURRED_AT", "Event", "Location"): "OCCURRED_AT",
    ("CONNECTED_TO", "Infrastructure", "Infrastructure"): "CONNECTED_TO",
    ("ASSOCIATED_WITH", "Person", "Person"): "ASSOCIATED_WITH_PERSON_PERSON",
    ("ASSOCIATED_WITH", "Person", "Organization"): "ASSOCIATED_WITH_PERSON_ORG",
    ("ASSOCIATED_WITH", "Organization", "Organization"): "ASSOCIATED_WITH_ORG_ORG",
}
