# Multi-Source Candidate Data Transformer — Technical Design

**Manjunath Patil** | manjunathpatil3155@gmail.com | Eightfold Engineering Intern Assignment (Jul–Dec 2026)

---

## Pipeline Architecture (Three Layers)

```
Sources (CSV, ATS JSON, GitHub API, Recruiter Notes .txt)
  │
  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ LAYER 1 — INGEST & EXTRACT                                        │
│ One adapter per source. Each maps native fields → canonical names. │
│ Outputs: List[EvidenceRecord{source, method, field, raw_value}]    │
│ A missing/corrupt source → logged warning, never a crash.         │
└──────────────────────────────┬──────────────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ LAYER 2 — CANONICAL ENGINE (deterministic, explainable)            │
│  1. Normalize: phones→E.164, dates→YYYY-MM, skills→canonical,     │
│     emails→lowercase, country→ISO-3166 α-2 (only if unambiguous)  │
│  2. Identity Resolution: cluster by email (primary), then E.164   │
│     phone (secondary). Name+company = weak flag only, never auto- │
│     merges — false merge in hiring is catastrophically worse than  │
│     false split. (Same principle as "wrong-but-confident > empty") │
│  3. Survivorship Merge: list fields (emails, skills) → union.     │
│     Scalar fields → winner via source trust table (below).        │
│     Tie-break: most complete value, then alphabetical by source.  │
│  4. Confidence Scoring: per-field formula (see below).             │
│  5. Internal Validation: check golden record against pydantic     │
│     canonical model before projection.                            │
│                                                                    │
│ Output: one CanonicalProfile (golden record) per candidate         │
└──────────────────────────────┬──────────────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ LAYER 3 — PROJECTION (runtime config, no code changes)             │
│ Reads golden record + JSON config. Selects/renames/remaps fields,  │
│ resolves "from" paths (plain, dot, array-map like skills[].name),  │
│ applies per-field normalize overrides, toggles provenance/         │
│ confidence, applies on_missing policy (null | omit | error).       │
│ Validates output against schema built dynamically from the config. │
└─────────────────────────────────────────────────────────────────────┘
```

## Canonical Schema & Normalization

| Field | Format | Rule |
|---|---|---|
| phones[] | E.164 via `phonenumbers` | Default region: IN (documented assumption, tagged `assumed_default_region` in provenance) |
| dates | YYYY-MM or YYYY | "present"/"current" → `null`. Year-only ("2021") stays "2021" — never inflated to "2021-01" (inventing a month violates the core principle) |
| country | ISO-3166 alpha-2 | Set only from structured field or unambiguous "City, Country" pattern; null otherwise |
| skills[] | Canonical name | Alias table (JS/ES6→JavaScript, K8s→Kubernetes, etc.) — scoped-down ESCO/O*NET pattern |
| emails[] | Lowercased, trimmed | Sorted by confidence descending — `emails[0]` is deterministically the highest-confidence email |

**Array ordering matters:** The example config uses `emails[0]` as primary_email. Arrays are sorted by confidence desc → alphabetical tiebreak, guaranteeing determinism across runs.

## Source Trust Table & Survivorship

Survivorship operates **field-level** (MDM pattern), not whole-record — different sources can win for different fields of the same person.

| Field | CSV | ATS JSON | GitHub API | Recruiter Notes |
|---|---|---|---|---|
| Name / Contact | ★★★ (0.9) | ★★★ (0.85) | ★★ (0.7) | ★★ (0.6) |
| Skills | ★★ (0.6) | ★★ (0.7) | ★★★ (0.9) | ★★ (0.5) |
| Headline/Title | ★★★ (0.8) | ★★★ (0.85) | ★★★ (0.8) | ★★ (0.5) |

## Confidence Formula

```
field_confidence = source_trust × extraction_certainty × agreement_boost
  • source_trust:       from table above (0.4–0.95)
  • extraction_certainty: 1.0 (direct field), 0.7 (regex/parsed), 0.5 (inferred)
  • agreement_boost:    min(1.0, 0.85 + 0.15 × n_agreeing_sources)
overall_confidence = weighted_mean(field_confidences)
  weights: name=3, email=3, phone=2, skills=2, headline=1, location=1
Bands: 0.85–1.0 High | 0.60–0.84 Medium | 0.30–0.59 Low | null = unknown (never 0)
```

## Configurable Output (The Required Twist)

The config JSON is **never baked into the engine** — Layer 3 reads it at runtime. Path resolution supports four shapes: plain (`full_name`), dot (`location.city`), array-index (`emails[0]`), and array-map (`skills[].name`). Conflict rule: `required: true` + `on_missing: "omit"` → required wins, treated as error — silently dropping a required field would itself be a "confidently wrong" output.

**`candidate_id`:** SHA-256 of `sorted(emails) + normalized_name`. If no emails exist, source-specific candidate keys (GitHub usernames, ATS IDs) are included to prevent collisions between email-less candidates sharing a name.

## Edge Cases Handled

1. **Missing/corrupt source** → skip with warning, continue. One bad source never crashes the batch.
2. **Same person, conflicting values** (e.g., two CSV rows with same email, different titles) → email-based clustering, field-level survivorship, losing value preserved in provenance.
3. **Phone without country code** → default region IN via `phonenumbers`, tagged `assumed_default_region` in provenance.
4. **GitHub API failure** → 404 tagged `not_found`. 403 checked against `x-ratelimit-remaining` header: 0 = `rate_limited`, non-zero = genuine `forbidden`. 429 = `rate_limited`. 401 = `auth_required` with log hint to set `GITHUB_TOKEN` env var.
5. **Duplicate rows in same source** → collapse after normalization, don't double-count toward confidence.
6. **Name-only match across clusters** → logged as potential match for manual review, never auto-merged. Two "Priya Sharma"s at different companies are different people.

**Documented field gaps in sample output:**
- `years_experience`: populated only when a source explicitly states it (e.g., recruiter notes "5 years experience"). `null` for candidates without this data — never computed from employment dates since none of the implemented sources provide date ranges.
- `location.region`: always `null` — none of the four implemented source types provide a sub-national administrative division.
- `headline`: populated from GitHub bio or ATS title, `null` when absent. Never invented.

## Deliberate Descoping

- **LinkedIn**: no public API without paid partnership; scraping violates ToS.
- **Resume PDF/DOCX**: reliable prose→structure extraction is an NLP sub-problem; shipping a brittle regex parser would be dishonest.
- **Blocking for scale**: at the assignment's test size, O(n²) comparison is fine. At production scale, email-domain blocking would be the next step.

*Sources implemented: Recruiter CSV + ATS JSON (structured) | GitHub API + Recruiter Notes (unstructured) — 4 sources, 2 per group.*
