"""spaCy + GLiNER NER pipeline for entity extraction."""

import logging
from datetime import datetime
from uuid import uuid4

import spacy
from gliner import GLiNER

from backend.ontology.schema import ExtractedEntity

logger = logging.getLogger(__name__)

# Mapping from spaCy NER labels to our ontology types
SPACY_LABEL_MAP: dict[str, str] = {
    "PERSON": "Person",
    "ORG": "Organization",
    "GPE": "Location",
    "LOC": "Location",
    "FAC": "Location",
    "EVENT": "Event",
    "NORP": "Organization",
    "MONEY": "Financial",
}

# Custom entity types for GLiNER second pass
GLINER_LABELS: list[str] = [
    "person",
    "organization",
    "location",
    "event",
    "infrastructure",
    "ip_address",
    "domain",
    "financial_entity",
    "weapon_system",
    "military_unit",
    "political_party",
    "government_agency",
]

GLINER_LABEL_MAP: dict[str, str] = {
    "person": "Person",
    "organization": "Organization",
    "location": "Location",
    "event": "Event",
    "infrastructure": "Infrastructure",
    "ip_address": "Infrastructure",
    "domain": "Infrastructure",
    "financial_entity": "Financial",
    "weapon_system": "Infrastructure",
    "military_unit": "Organization",
    "political_party": "Organization",
    "government_agency": "Organization",
}


class NERPipeline:
    """Two-pass NER pipeline using spaCy and GLiNER."""

    def __init__(self, spacy_model: str = "en_core_web_sm",
                 gliner_model: str = "urchade/gliner_multi-v2.1") -> None:
        self._spacy_nlp = None
        self._gliner_model = None
        self._spacy_model_name = spacy_model
        self._gliner_model_name = gliner_model

    @property
    def spacy_nlp(self):
        """Lazy-load spaCy model."""
        if self._spacy_nlp is None:
            try:
                self._spacy_nlp = spacy.load(self._spacy_model_name)
                logger.info("Loaded spaCy model: %s", self._spacy_model_name)
            except OSError:
                logger.warning("spaCy model %s not found, downloading...",
                               self._spacy_model_name)
                spacy.cli.download(self._spacy_model_name)
                self._spacy_nlp = spacy.load(self._spacy_model_name)
        return self._spacy_nlp

    @property
    def gliner(self):
        """Lazy-load GLiNER model."""
        if self._gliner_model is None:
            self._gliner_model = GLiNER.from_pretrained(self._gliner_model_name)
            logger.info("Loaded GLiNER model: %s", self._gliner_model_name)
        return self._gliner_model

    def extract(self, text: str, source_document_id: str = "") -> list[ExtractedEntity]:
        """Run the full NER pipeline on text.

        1. spaCy for standard entity types.
        2. GLiNER for domain-specific entities.
        3. Deduplicate by name+type.

        Args:
            text: The text to extract entities from.
            source_document_id: The source document ID for provenance.

        Returns:
            List of deduplicated extracted entities.
        """
        entities: dict[tuple[str, str], ExtractedEntity] = {}

        # Pass 1: spaCy
        spacy_entities = self._spacy_extract(text, source_document_id)
        for entity in spacy_entities:
            key = (entity.name.lower(), entity.entity_type)
            if key not in entities or entity.confidence > entities[key].confidence:
                entities[key] = entity

        # Pass 2: GLiNER
        gliner_entities = self._gliner_extract(text, source_document_id)
        for entity in gliner_entities:
            key = (entity.name.lower(), entity.entity_type)
            if key not in entities or entity.confidence > entities[key].confidence:
                entities[key] = entity

        result = list(entities.values())
        logger.info("Extracted %d unique entities from text (%d chars)",
                     len(result), len(text))
        return result

    def _spacy_extract(self, text: str,
                       source_document_id: str) -> list[ExtractedEntity]:
        """First pass: extract entities using spaCy."""
        doc = self.spacy_nlp(text)
        entities = []
        for ent in doc.ents:
            entity_type = SPACY_LABEL_MAP.get(ent.label_)
            if entity_type:
                entities.append(ExtractedEntity(
                    id=uuid4().hex,
                    name=ent.text.strip(),
                    entity_type=entity_type,
                    confidence=0.75,  # spaCy default confidence
                    source_text=ent.sent.text if ent.sent else "",
                    source_document_id=source_document_id,
                    extracted_at=datetime.utcnow(),
                    attributes={"extractor": "spacy", "label": ent.label_},
                ))
        return entities

    def _gliner_extract(self, text: str,
                        source_document_id: str) -> list[ExtractedEntity]:
        """Second pass: extract domain-specific entities using GLiNER."""
        entities = []
        try:
            predictions = self.gliner.predict_entities(
                text, GLINER_LABELS, threshold=0.5
            )
            for pred in predictions:
                entity_type = GLINER_LABEL_MAP.get(pred["label"])
                if entity_type:
                    entities.append(ExtractedEntity(
                        id=uuid4().hex,
                        name=pred["text"].strip(),
                        entity_type=entity_type,
                        confidence=float(pred.get("score", 0.5)),
                        source_text=text[max(0, pred["start"] - 50):pred["end"] + 50],
                        source_document_id=source_document_id,
                        extracted_at=datetime.utcnow(),
                        attributes={
                            "extractor": "gliner",
                            "label": pred["label"],
                        },
                    ))
        except Exception as e:
            logger.error("GLiNER extraction failed: %s", e)

        return entities
