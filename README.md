# Multi-Source Candidate Data Transformer

**Eightfold AI — Engineering Intern Assignment (Jul–Dec 2026)**  
Manjunath Patil | manjunathpatil3155@gmail.com

---

## What This Does

A **data pipeline** that ingests candidate profiles from multiple, messy, real-world sources—each with its own format and field names—and produces a single, clean, **canonical output** per candidate. The output schema is runtime-configurable through a JSON config file (no code changes needed).

**Core principle:** "Wrong-but-confident is worse than honestly-empty." Every design decision follows this — if we don't know something, we say `null`, never invent a value.

**Sources handled:**
| Source | Type | Example |
|---|---|---|
| Recruiter CSV export | Structured | `name,email,phone,current_company,title` |
| ATS JSON blob | Structured (mismatched field names) | `applicant_name`, `contact_email`, `mobile_number` |
| GitHub REST API | Unstructured (API) | Profile + repo languages → skills |
| Recruiter Notes | Unstructured (free text) | "Spoke with Priya on 15th June…" |

**Descoped (with reasoning):**
- **LinkedIn**: no public API; scraping violates their Terms of Service.
- **Resume PDF/DOCX**: reliable prose→structure extraction is an NLP sub-problem; a brittle regex parser would be dishonest.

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

# (Optional but recommended) Set GitHub token for API access
# Without token: 60 requests/hour. With token: 5000 requests/hour.
# Required for batches with many GitHub profiles.
export GITHUB_TOKEN=your_token_here        # Linux/Mac
# $env:GITHUB_TOKEN="your_token_here"      # PowerShell
```

### Run with Default Config (all 13 fields)

```bash
python main.py --sources data/sample/ --config config/default_config.json --output data/output/default_output.json
```

### Run with Custom Config (5 remapped fields)

```bash
python main.py --sources data/sample/ --config config/custom_config.json --output data/output/custom_output.json
```

### Run Tests (72 tests)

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
│  A missing/corrupt source → warning, never crash.  │
│  Output: List[EvidenceRecord]                      │
└──────────────────────┬─────────────────────────────┘
                       ▼
┌────────────────────────────────────────────────────┐
│  LAYER 2 — CANONICAL ENGINE                        │
│  1. Normalize (E.164 phones, canonical skills...)  │
│  2. Identity Resolution (email→phone clustering)   │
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
│   ├── default_config.json          # Full canonical output (all 13 fields)
│   └── custom_config.json           # Subset with field remapping (5 fields)
├── data/
│   ├── sample/                      # Input source files
│   │   ├── recruiter_export.csv
│   │   ├── ats_candidates.json
│   │   ├── github_urls.txt
│   │   └── recruiter_notes/
│   │       ├── note_001.txt
│   │       └── note_002.txt
│   └── output/                      # Generated outputs (committed)
│       ├── default_output.json
│       └── custom_output.json
├── src/
│   ├── adapters/                    # Layer 1: Source adapters
│   │   ├── base.py                  # Abstract adapter with _safe_extract()
│   │   ├── csv_adapter.py           # Recruiter CSV
│   │   ├── ats_json_adapter.py      # ATS JSON (mismatched field names)
│   │   ├── github_adapter.py        # GitHub REST API (with GITHUB_TOKEN support)
│   │   └── recruiter_notes_adapter.py  # Free text regex extraction
│   ├── engine/                      # Layer 2: Canonical engine
│   │   ├── normalizer.py            # Phone/email/skill/date normalization
│   │   ├── identity_resolver.py     # Union-Find identity clustering
│   │   ├── merger.py                # Survivorship rules → golden record
│   │   └── confidence.py            # Confidence scoring formula
│   ├── projection/                  # Layer 3: Config-driven output
│   │   ├── projector.py             # Path resolution + field mapping
│   │   └── validator.py             # Dynamic schema validation
│   ├── models/                      # Data models (pydantic)
│   │   ├── evidence.py              # EvidenceRecord (Layer 1 output)
│   │   └── canonical.py             # CanonicalProfile (golden record)
│   └── utils/
│       ├── skill_taxonomy.py        # ~100 skill aliases → canonical names
│       └── constants.py             # Source trust table, field weights
├── tests/
│   ├── test_normalizer.py           # 27 normalization tests
│   ├── test_edge_cases.py           # 11 edge case tests
│   └── test_hard_cases.py           # 34 hard stress tests
└── docs/
    └── design.md                    # One-page design document (also exported as PDF)
```

## Key Design Decisions

### Identity Resolution: Conservative Merge
- **Primary key**: email (exact match after normalization)
- **Secondary key**: E.164 phone (globally unique)
- **Name overlap**: detected and logged as a potential match, but **never auto-merged**. Two "Priya Sharma"s at different companies are different people. False merge in hiring is catastrophically worse than false split.
- **Philosophy**: conservative by default — we prefer two records for the same person over one record mixing two people's data.

### Normalization
- **Phones**: E.164 via Google's `phonenumbers` library. Default region IN when no country code present (documented assumption, tagged `assumed_default_region` in provenance)
- **Skills**: Canonical alias table (~100 entries). "K8s" → "Kubernetes", "JS" → "JavaScript". Unknown skills are title-cased and passed through — never rejected.
- **Dates**: YYYY-MM when month is known, YYYY when only year is stated. "2021" stays "2021" — never inflated to "2021-01" (inventing a month violates the core principle). "present"/"current" → `null`.
- **Country**: ISO-3166 alpha-2, set only when unambiguous. Never guessed from bare city names.

### Survivorship (Conflict Resolution)
Field-level survivorship (MDM pattern): different sources can win for different fields of the same person.
- **List fields** (emails, skills): union of all values, deduplicated
- **Scalar fields** (name, headline): winner by source trust weight
- **Tie-break**: most complete value → alphabetical source name (deterministic)

### Candidate ID
`candidate_id` = SHA-256 of `sorted(emails) + normalized_name`. If no emails exist, source-specific candidate keys (GitHub usernames, ATS IDs) are included to prevent collisions between email-less candidates sharing a name. Deterministic — same inputs always produce the same ID.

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

Path resolution supports four shapes: `full_name` (plain), `location.city` (dot), `skills[].name` (array-map), `emails[0]` (array-index).

## Edge Cases Handled

1. **Missing/corrupt source** → logged warning, pipeline continues. One bad source never crashes the batch.
2. **Conflicting values across sources** → field-level survivorship with source trust weights. Losing value preserved in provenance.
3. **Phone without country code** → default region IN via `phonenumbers`, tagged `assumed_default_region` in provenance.
4. **GitHub API failures** → each HTTP error tagged differently in provenance:
   - 404 → `not_found`
   - 403 → checks `x-ratelimit-remaining` header: 0 = `rate_limited`, otherwise `forbidden`
   - 429 → `rate_limited`
   - 401 → `auth_required` (with log hint to set `GITHUB_TOKEN`)
5. **Duplicate rows in same source** → collapsed after normalization, not double-counted for confidence.
6. **`required: true` + `on_missing: "omit"` conflict** → required wins, treated as error. Silently dropping a required field would itself be "confidently wrong."
7. **Name-only match across clusters** → logged as potential match for manual review, never auto-merged.
8. **Year-only dates** → "2021" stays "2021", never inflated to "2021-01".

## Documented Field Gaps in Sample Output

These fields are `null` in the sample output because the sample data genuinely lacks this information — not because of a bug:

| Field | Why null | When it would be populated |
|---|---|---|
| `years_experience` | Populated only when a source explicitly states it (Priya: 5.0 from recruiter notes). `null` for others because no source mentions their years. | Recruiter note says "X years experience" |
| `location.region` | None of the four implemented source types provide a sub-national administrative division (state/province). | A source explicitly includes region data |
| `headline` | Populated from GitHub bio or ATS title when available. | GitHub bio set, or ATS includes a headline field |

## Dependencies

| Library | Purpose |
|---|---|
| `phonenumbers` (≥8.13) | Phone → E.164 normalization (Google's libphonenumber port) |
| `pydantic` (≥2.0) | Schema validation and data modeling |
| `requests` (≥2.31) | GitHub REST API calls |
| `python-dateutil` (≥2.8) | Flexible date string parsing |
| `pytest` (≥7.4) | Test framework |

## Tests (72 passing)

| Test File | Count | What It Covers |
|---|---|---|
| `test_normalizer.py` | 27 | Phone formats (E.164, international), email lowercasing, skill aliases, date parsing, location parsing, Unicode preservation |
| `test_edge_cases.py` | 11 | Missing files, same-email merge, duplicate rows, projection `on_missing` policies, array path resolution |
| `test_hard_cases.py` | 34 | Garbage inputs (empty/binary/wrong-structure files), Unicode names, international phones, multi-source merge, skill deduplication across sources, full PDF schema compliance, byte-for-byte determinism, all 4 config path shapes |

## Sample Output

See [`data/output/default_output.json`](data/output/default_output.json) (all 13 fields) and [`data/output/custom_output.json`](data/output/custom_output.json) (5 remapped fields) for full example outputs from the sample data.

**Sample run (5 candidates from 3 sources, GitHub requires token):**
```
📥 Layer 1: Source Discovery & Extraction
  → ats_json: 46 evidence records
  → github: 2 evidence records (auth_required without GITHUB_TOKEN)
  → csv: 29 evidence records
  → notes: 24 evidence records
  Total: 101 evidence records

⚙️  Layer 2: Canonical Engine
  Resolved 99 records into 5 candidate clusters
  ✓ Priya Sharma   (confidence: 0.88, years_experience: 5.0)
  ✓ Rahul Mehta     (confidence: 0.94)
  ✓ Manjunath Patil (confidence: 0.97)
  ✓ Ananya Reddy    (confidence: 0.94)
  ✓ John Doe        (confidence: 0.92)

📤 Layer 3: Projection → data/output/default_output.json
✅ Pipeline complete. 5 candidate(s) processed.
```
