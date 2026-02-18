# Artemis Hunter

OSINT Intelligence Analysis Platform. Ingests unstructured and structured data from open sources, extracts entities and relationships using NLP, stores them in a knowledge graph, and enables Claude-assisted analytical querying.

## Architecture

```
                  ┌──────────────┐
                  │  Data Sources│
                  │ (GDELT, RSS, │
                  │  Documents)  │
                  └──────┬───────┘
                         │
                  ┌──────▼───────┐
                  │   Ingest     │
                  │  Pipeline    │
                  └──────┬───────┘
                         │
              ┌──────────▼──────────┐
              │     Apache Kafka    │
              │  raw.documents      │
              │  raw.feeds          │
              └──────────┬──────────┘
                         │
              ┌──────────▼──────────┐
              │  Extraction Pipeline│
              │  spaCy + GLiNER     │
              └──────────┬──────────┘
                         │
              ┌──────────▼──────────┐
              │  entities.extracted │
              │  graph.updates      │
              └──────────┬──────────┘
                         │
              ┌──────────▼──────────┐
              │   Kuzu Graph DB    │
              │  (Knowledge Graph) │
              └──────────┬──────────┘
                         │
              ┌──────────▼──────────┐
              │  Claude Reasoning   │
              │  Agent (LangGraph)  │
              └──────────┬──────────┘
                         │
              ┌──────────▼──────────┐
              │  FastAPI + Frontend │
              └─────────────────────┘
```

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Graph Database | Kuzu (embedded) |
| Message Streaming | Apache Kafka |
| NLP / NER | spaCy + GLiNER |
| Agent Orchestration | LangGraph |
| RAG Layer | LlamaIndex |
| AI Backbone | Claude (sonnet for reasoning, haiku for extraction) |
| Backend API | FastAPI |
| Graph Visualization | Cytoscape.js |
| Audit Storage | SQLite |
| Web Scraping | Playwright |
| Deployment | Docker Compose |
| Schema Validation | Pydantic |

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Anthropic API key

### Setup

1. Clone the repository and configure environment:

```bash
cp .env.example .env
# Edit .env and set your ANTHROPIC_API_KEY
```

2. Start all services:

```bash
docker compose up --build
```

3. Access the platform:
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API docs: http://localhost:8000/docs

### Local Development

```bash
# Install backend dependencies
cd backend
pip install -r requirements.txt
python -m spacy download en_core_web_sm

# Initialize databases
python -m backend.ontology.seed

# Run the API server
uvicorn backend.main:app --reload

# Run tests
pytest tests/ -v
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/ingest/document` | Upload a file or URL for ingestion |
| `POST` | `/ingest/scrape` | Trigger Playwright scraper on a URL |
| `GET` | `/graph/entity/{type}/{id}` | Get entity node + relationships |
| `GET` | `/graph/search` | Search entities by name/type |
| `GET` | `/graph/path` | Find path between two entities |
| `POST` | `/query` | Submit natural language query to Claude |
| `GET` | `/audit/queries` | Retrieve query audit log |
| `GET` | `/audit/ingest` | Retrieve ingest audit log |
| `GET` | `/health` | Health check |

## Ontology

### Entity Types

- **Person** — Individuals with name, aliases, nationality
- **Organization** — Companies, groups, agencies
- **Location** — Places with coordinates and country
- **Event** — Incidents, meetings, operations
- **Document** — Ingested source documents
- **Infrastructure** — Servers, domains, IP addresses
- **Financial** — Accounts, transactions

### Relationship Types

- `MEMBER_OF` — Person to Organization
- `AFFILIATED_WITH` — Person/Org to Organization
- `LOCATED_AT` — Person/Org/Event to Location
- `PARTICIPATED_IN` — Person/Org to Event
- `MENTIONED_IN` — Any entity to Document
- `ASSOCIATED_WITH` — Generic fallback
- `CONTROLS` — Person/Org to Infrastructure/Financial
- `OCCURRED_AT` — Event to Location
- `CONNECTED_TO` — Infrastructure to Infrastructure

All relationships carry `confidence_score`, `source_document_id`, and `extracted_at`.

## Kafka Topics

| Topic | Purpose |
|-------|---------|
| `raw.documents` | Raw ingested documents/files |
| `raw.feeds` | Streaming feed data (GDELT, RSS) |
| `entities.extracted` | NER pipeline output |
| `graph.updates` | Queued node/relationship writes |
| `queries.log` | Claude query audit trail |

## Project Structure

```
artemis-hunter/
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── main.py              # FastAPI application
│   ├── config.py             # Environment configuration
│   ├── ontology/             # Pydantic models + Kuzu schema
│   ├── kafka/                # Kafka producers and consumers
│   ├── ingest/               # Data ingestion (documents, feeds, scraper)
│   ├── extraction/           # NER + relationship extraction
│   ├── graph/                # Kuzu client, reader, writer
│   ├── reasoning/            # LangGraph agent + Claude tools
│   ├── api/                  # FastAPI routes + middleware
│   └── audit/                # SQLite audit logger
├── frontend/
│   ├── index.html
│   └── src/                  # Cytoscape.js visualization + query UI
├── scripts/
│   ├── init_kafka.sh
│   └── init_db.sh
└── tests/
```

## License

Proprietary. All rights reserved.
