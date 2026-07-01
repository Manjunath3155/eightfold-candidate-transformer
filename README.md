# Multi-Source Candidate Data Transformer

**Eightfold AI — Engineering Intern Assignment (Jul–Dec 2026)**  
Manjunath Patil | manjunathpatil3155@gmail.com

---

## What This Does

A **data pipeline** that ingests candidate profiles from multiple, messy, real-world sources—each with its own format and field names—and produces a single, clean, **canonical output** per candidate. The output schema is runtime-configurable through a JSON config file (no code changes needed).

**Sources handled:**
| Source | Type | Example |
|---|---|---|
| Recruiter CSV export | Structured | `name,email,phone,current_company,title` |
| ATS JSON blob | Structured (mismatched field names) | `applicant_name`, `contact_email`, `mobile_number` |
| GitHub REST API | Unstructured (API) | Profile + repo languages → skills |
| Recruiter Notes | Unstructured (free text) | "Spoke with Priya on 15th June…" |

## Quick Start

### Prerequisites
- Python 3.10+ (tested on 3.13)
- `pip` for dependency installation

### Setup

```bash
# Clone and enter the project
git clone https://github.com/Manjunath3155/eightfold-candidate-transformer.git
cd eightfold-candidate-transformer

# Install dependencies
pip install -r requirements.txt

# (Optional) Set GitHub token for higher API rate limits (60 → 5000 req/hour)
# Required for large batches with many GitHub profiles
export GITHUB_TOKEN=your_token_here  # Linux/Mac
# $env:GITHUB_TOKEN="your_token_here"  # PowerShell
```

### Run with Default Config

```bash
python main.py --sources data/sample/ --config config/default_config.json --output data/output/default_output.json
```

### Run with Custom Config

```bash
python main.py --sources data/sample/ --config config/custom_config.json --output data/output/custom_output.json
```

### Run Tests

```bash
python -m pytest tests/ -v
```

### CLI Options

```
python main.py --help

Options:
  --sources, -s     Directory containing source files (auto-discovered by type)
  --config, -c      Path to projection config JSON (default: config/default_config.json)
  --output, -o      Path to write output JSON (default: stdout)
  --csv             Path to recruiter CSV (overrides auto-discovery)
  --ats-json        Path to ATS JSON (overrides auto-discovery)
  --github          Path to GitHub usernames file (overrides auto-discovery)
  --notes           Path to recruiter notes file/directory (overrides auto-discovery)
  --verbose, -v     Enable debug logging
```

## Architecture

```
Sources (CSV, ATS JSON, GitHub API, Recruiter Notes .txt)
  │
  ▼
┌────────────────────────────────────────────────────┐
│  LAYER 1 — INGEST (Source Adapters)                │
│  One adapter per source type.                      │
│  Maps native fields → canonical field names.       │
│  Output: List[EvidenceRecord]                      │
└──────────────────────┬─────────────────────────────┘
                       ▼
┌────────────────────────────────────────────────────┐
│  LAYER 2 — CANONICAL ENGINE                        │
│  1. Normalize (E.164 phones, canonical skills...)  │
│  2. Identity Resolution (email→phone→name cluster) │
│  3. Survivorship Merge (field-level, source trust) │
│  4. Confidence Scoring (per-field + overall)       │
│  Output: one CanonicalProfile per candidate        │
└──────────────────────┬─────────────────────────────┘
                       ▼
┌────────────────────────────────────────────────────┐
│  LAYER 3 — PROJECTION                             │
│  Runtime JSON config → select/rename/remap fields  │
│  Path resolution: plain, dot, array-map, index     │
│  Missing value policy: null | omit | error         │
│  Output: config-driven JSON                        │
└────────────────────────────────────────────────────┘
```

## Project Structure

```
├── main.py                          # CLI entry point
├── requirements.txt                 # Python dependencies
├── config/
│   ├── default_config.json          # Full canonical output
│   └── custom_config.json           # Subset with field remapping
├── data/
│   ├── sample/                      # Input source files
│   │   ├── recruiter_export.csv
│   │   ├── ats_candidates.json
│   │   ├── github_urls.txt
│   │   └── recruiter_notes/
│   │       ├── note_001.txt
│   │       └── note_002.txt
│   └── output/                      # Generated outputs
│       ├── default_output.json
│       └── custom_output.json
├── src/
│   ├── adapters/                    # Layer 1: Source adapters
│   │   ├── base.py                  # Abstract adapter interface
│   │   ├── csv_adapter.py           # Recruiter CSV
│   │   ├── ats_json_adapter.py      # ATS JSON (mismatched fields)
│   │   ├── github_adapter.py        # GitHub REST API
│   │   └── recruiter_notes_adapter.py  # Free text extraction
│   ├── engine/                      # Layer 2: Canonical engine
│   │   ├── normalizer.py            # Phone/email/skill/date normalization
│   │   ├── identity_resolver.py     # Union-Find identity clustering
│   │   ├── merger.py                # Survivorship rules → golden record
│   │   └── confidence.py            # Confidence scoring formula
│   ├── projection/                  # Layer 3: Config-driven output
│   │   ├── projector.py             # Path resolution + field mapping
│   │   └── validator.py             # Dynamic schema validation
│   ├── models/                      # Data models
│   │   ├── evidence.py              # EvidenceRecord (Layer 1 output)
│   │   └── canonical.py             # CanonicalProfile (golden record)
│   └── utils/
│       ├── skill_taxonomy.py        # ~100 skill aliases → canonical names
│       └── constants.py             # Source trust table, field weights
├── tests/
│   ├── test_normalizer.py           # 27 normalization tests
│   └── test_edge_cases.py           # 11 edge case tests
└── docs/
    └── design.md                    # One-page design document
```

## Key Design Decisions

### Identity Resolution: Conservative Merge
- **Primary key**: email (exact match after normalization)
- **Secondary key**: E.164 phone (globally unique)
- **Tertiary**: exact name match (for GitHub profiles lacking public email)
- **Philosophy**: false merge (two people fused) is catastrophically worse than false split (same person left separate) in hiring

### Normalization
- **Phones**: E.164 via Google's `phonenumbers` library. Default region IN when no country code present (documented assumption, tagged in provenance)
- **Skills**: Canonical alias table (~100 entries). "K8s" → "Kubernetes", "JS" → "JavaScript"
- **Dates**: YYYY-MM. "present"/"current" → `null` (means active, not unknown)
- **Country**: ISO-3166 alpha-2, set only when unambiguous. Never guessed from bare city names

### Survivorship (Conflict Resolution)
Field-level survivorship (MDM pattern): different sources can win for different fields of the same person.
- **List fields** (emails, skills): union of all values, deduplicated
- **Scalar fields** (name, headline): winner by source trust weight
- **Tie-break**: most complete value → alphabetical source name (deterministic)

### Configurable Output (No Code Changes)
The config JSON controls which fields appear, how they're named, and what happens when data is missing:

```json
{
  "fields": [
    { "path": "primary_email", "from": "emails[0]", "type": "string", "required": true },
    { "path": "skills", "from": "skills[].name", "type": "string[]" }
  ],
  "include_confidence": true,
  "on_missing": "null"
}
```

Path resolution supports: `full_name` (plain), `location.city` (dot), `skills[].name` (array-map), `emails[0]` (array-index).

## Edge Cases Handled

1. **Missing/corrupt source** → logged warning, pipeline continues. One bad source never crashes the batch
2. **Conflicting values across sources** → field-level survivorship with source trust weights
3. **Phone without country code** → default region IN via `phonenumbers`, tagged `assumed_default_region` in provenance
4. **GitHub API 404 vs 403/429** → tagged differently (`not_found` vs `rate_limited`)
5. **Duplicate rows in same source** → collapsed after normalization, not double-counted for confidence
6. **`required: true` + `on_missing: "omit"` conflict** → required wins, treated as error

## Dependencies

| Library | Purpose |
|---|---|
| `phonenumbers` (≥8.13) | Phone → E.164 normalization (Google's libphonenumber port) |
| `pydantic` (≥2.0) | Schema validation and data modeling |
| `requests` (≥2.31) | GitHub REST API calls |
| `python-dateutil` (≥2.8) | Flexible date string parsing |
| `pytest` (≥7.4) | Test framework |

## Sample Output

See [`data/output/default_output.json`](data/output/default_output.json) and [`data/output/custom_output.json`](data/output/custom_output.json) for full example outputs from the sample data.
