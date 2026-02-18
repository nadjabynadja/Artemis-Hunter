"""Tests for the ontology schema models."""

from datetime import date, datetime

from backend.ontology.schema import (
    Person,
    Organization,
    Location,
    Event,
    Document,
    Infrastructure,
    Financial,
    ExtractedEntity,
    ExtractedRelationship,
    RelationshipType,
    SensitivityTag,
    ENTITY_TYPE_TO_MODEL,
    KUZU_NODE_TABLES,
    KUZU_REL_TABLES,
    RELATIONSHIP_TABLE_MAP,
)


def test_person_model():
    p = Person(name="John Doe", nationality="US")
    assert p.name == "John Doe"
    assert p.nationality == "US"
    assert p.sensitivity_tag == SensitivityTag.UNCLASSIFIED
    assert p.aliases == []
    assert p.id  # should have auto-generated ID


def test_person_with_all_fields():
    p = Person(
        name="Jane Smith",
        aliases=["JS", "Agent J"],
        nationality="UK",
        date_of_birth=date(1990, 5, 15),
        notes="Test person",
        sensitivity_tag=SensitivityTag.SENSITIVE,
    )
    assert p.aliases == ["JS", "Agent J"]
    assert p.date_of_birth == date(1990, 5, 15)
    assert p.sensitivity_tag == SensitivityTag.SENSITIVE


def test_organization_model():
    org = Organization(
        name="Acme Corp",
        org_type="Corporation",
        country="US",
    )
    assert org.name == "Acme Corp"
    assert org.org_type == "Corporation"


def test_location_model():
    loc = Location(
        name="Washington DC",
        coordinates="38.9072,-77.0369",
        location_type="City",
        country="US",
    )
    assert loc.coordinates == "38.9072,-77.0369"


def test_event_model():
    evt = Event(
        name="Meeting Alpha",
        event_type="Meeting",
        date=date(2024, 1, 15),
        description="A test event",
    )
    assert evt.event_type == "Meeting"


def test_document_model():
    doc = Document(
        title="Report 2024",
        source_url="https://example.com/report",
        raw_text="Some text content",
    )
    assert doc.title == "Report 2024"
    assert isinstance(doc.ingested_at, datetime)


def test_infrastructure_model():
    infra = Infrastructure(
        name="Server Alpha",
        infra_type="Server",
        ip_address="192.168.1.1",
        domain="alpha.example.com",
    )
    assert infra.ip_address == "192.168.1.1"


def test_financial_model():
    fin = Financial(
        entity_name="Account X",
        account_type="Bank",
        amount=50000.0,
        currency="USD",
    )
    assert fin.amount == 50000.0


def test_extracted_entity():
    entity = ExtractedEntity(
        name="Test Entity",
        entity_type="Person",
        confidence=0.85,
        source_document_id="doc123",
    )
    assert entity.confidence == 0.85
    assert entity.entity_type == "Person"


def test_extracted_entity_confidence_bounds():
    entity = ExtractedEntity(
        name="Test", entity_type="Person", confidence=0.0
    )
    assert entity.confidence == 0.0

    entity = ExtractedEntity(
        name="Test", entity_type="Person", confidence=1.0
    )
    assert entity.confidence == 1.0


def test_extracted_relationship():
    rel = ExtractedRelationship(
        source_entity_id="e1",
        target_entity_id="e2",
        relationship_type=RelationshipType.AFFILIATED_WITH,
        confidence_score=0.75,
        source_document_id="doc1",
    )
    assert rel.relationship_type == RelationshipType.AFFILIATED_WITH
    assert rel.confidence_score == 0.75


def test_entity_type_to_model_mapping():
    assert "Person" in ENTITY_TYPE_TO_MODEL
    assert "Organization" in ENTITY_TYPE_TO_MODEL
    assert "Location" in ENTITY_TYPE_TO_MODEL
    assert "Event" in ENTITY_TYPE_TO_MODEL
    assert "Document" in ENTITY_TYPE_TO_MODEL
    assert "Infrastructure" in ENTITY_TYPE_TO_MODEL
    assert "Financial" in ENTITY_TYPE_TO_MODEL
    assert len(ENTITY_TYPE_TO_MODEL) == 7


def test_kuzu_schema_completeness():
    assert len(KUZU_NODE_TABLES) == 7
    assert len(KUZU_REL_TABLES) > 0


def test_relationship_table_map():
    # Verify key relationships are mapped
    assert ("MEMBER_OF", "Person", "Organization") in RELATIONSHIP_TABLE_MAP
    assert ("AFFILIATED_WITH", "Person", "Organization") in RELATIONSHIP_TABLE_MAP
    assert ("LOCATED_AT", "Person", "Location") in RELATIONSHIP_TABLE_MAP
    assert ("OCCURRED_AT", "Event", "Location") in RELATIONSHIP_TABLE_MAP
    assert ("CONNECTED_TO", "Infrastructure", "Infrastructure") in RELATIONSHIP_TABLE_MAP


def test_relationship_types_enum():
    assert RelationshipType.MEMBER_OF.value == "MEMBER_OF"
    assert RelationshipType.ASSOCIATED_WITH.value == "ASSOCIATED_WITH"
    assert len(RelationshipType) == 9


def test_sensitivity_tags():
    assert len(SensitivityTag) == 3
    assert SensitivityTag.UNCLASSIFIED.value == "UNCLASSIFIED"
