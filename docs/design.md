# Multi-Source Candidate Data Transformer - Technical Design

**Manjunath Patil** | manjunathpatil3155@gmail.com

Eightfold AI - Engineering Intern Assignment (Jul-Dec 2026)

---

## Pipeline Architecture (Three Layers)

**Layer 1 - Ingest and Extract**

One adapter per source type. Each maps native field names to canonical field names and outputs a list of EvidenceRecord objects. A missing or corrupt source is caught by _safe_extract(), logged as a warning, and returns an empty list -- the batch never crashes.

Sources: Recruiter CSV, ATS JSON blob, GitHub REST API, Recruiter Notes (.txt)

**Layer 2 - Canonical Engine**

Operates on evidence records from all sources in four deterministic steps:

1. **Normalize** - phones to E.164 via Google phonenumbers library; emails to lowercase; dates to YYYY-MM or YYYY (year-only stays as-is, never inflated to YYYY-01); skills through a canonical alias table; country to ISO-3166 alpha-2 only when unambiguous.
2. **Identity Resolution** - Union-Find clustering, email-first (primary key), then E.164 phone (secondary key). Name-only overlaps are detected and logged as potential matches but never auto-merged. False merge in hiring is catastrophically worse than false split.
3. **Survivorship Merge** - list fields (emails, skills, phones) take the union of all evidence. Scalar fields (name, headline, location) pick the winner by source trust weight. Tie-break is most-complete value then alphabetical source name for determinism.
4. **Confidence Scoring** - per-field formula applied, then importance-weighted mean across all fields to produce overall confidence.

Output: one CanonicalProfile (golden record) per candidate.

**Layer 3 - Projection**

Reads the golden record and a runtime JSON config. Selects, renames, and remaps fields with no code changes. Supports four path shapes: plain (full_name), dot (location.city), array-index (emails[0]), and array-map (skills[].name). Missing value policy is configurable per field: null, omit, or error. Validates output dynamically against the config schema.

---

## Canonical Schema and Normalization Rules

**phones[]** - E.164 format via Google phonenumbers library. When no country code is present, default region IN is assumed. This assumption is documented in provenance as assumed_default_region, distinct from a number that was explicitly dialled with a country code.

**dates** - YYYY-MM when the month is stated; YYYY when only a year is given. "2021" is stored as "2021", never "2021-01". Inventing a month that was never stated violates the core principle. "present" and "current" map to null, meaning active role, not unknown.

**skills[]** - Canonical alias table (~100 entries). JS, es6, and javascript all map to JavaScript. k8s and kubernetes both map to Kubernetes. Unknown skills are title-cased and passed through, never rejected.

**emails[]** - Lowercased and trimmed. Sorted by confidence descending, so emails[0] is always the highest-confidence address. Deterministic across runs.

**country** - ISO-3166 alpha-2, extracted only from an unambiguous "City, CC" pattern. Never guessed from a bare city name.

**candidate_id** - SHA-256 of sorted(emails) + normalized_name. When emails are absent, source-specific candidate keys (GitHub usernames, ATS IDs) are included to prevent collisions between email-less candidates sharing a name.

---

## Source Trust and Survivorship

Survivorship is field-level (MDM pattern): different sources can win for different fields of the same person.

**Name and contact fields:** CSV: 0.90 | ATS JSON: 0.85 | GitHub API: 0.70 | Recruiter Notes: 0.60

**Skills:** GitHub API: 0.90 | ATS JSON: 0.70 | CSV: 0.60 | Recruiter Notes: 0.50

**Headline / Title:** ATS JSON: 0.85 | CSV: 0.80 | GitHub API: 0.80 | Recruiter Notes: 0.50

---

## Confidence Formula

The per-field formula is: source_trust x extraction_certainty x agreement_boost

- source_trust: from trust values above, ranging from 0.40 to 0.95
- extraction_certainty: 1.0 for direct field, 0.7 for regex or parsed, 0.5 for inferred
- agreement_boost: min(1.0, 0.85 + 0.15 x number of agreeing sources)

Overall confidence is the importance-weighted mean of all field confidences.

Field weights: name=3, email=3, phone=2, skills=2, headline=1, location=1

Confidence bands: 0.85-1.0 High | 0.60-0.84 Medium | 0.30-0.59 Low | null = unknown

---

## Configurable Output (The Required Twist)

The config JSON is never baked into the engine -- Layer 3 reads it at runtime. Example:

`json
{
  "fields": [
    { "path": "primary_email", "from": "emails[0]", "required": true },
    { "path": "skills",        "from": "skills[].name" }
  ],
  "include_confidence": true,
  "on_missing": "null"
}
`

Conflict rule: required:true combined with on_missing:omit raises a ProjectionError. Silently dropping a required field is itself a confidently wrong output.

---

## Edge Cases Handled

1. **Missing or corrupt source** - skip with warning, batch continues. One bad source never crashes the pipeline.
2. **Same person, conflicting values** - email-based clustering, field-level survivorship; the losing value is preserved in the provenance audit trail.
3. **Phone without country code** - default region IN applied via phonenumbers, tagged assumed_default_region in provenance.
4. **GitHub API failures** - 404 tagged not_found. 403 checked against the x-ratelimit-remaining response header: zero means rate_limited, non-zero means forbidden. 429 is rate_limited. 401 is auth_required with a log hint to set the GITHUB_TOKEN environment variable. All cases continue gracefully.
5. **Duplicate rows in same source** - collapsed after normalization, not double-counted toward confidence.
6. **Name-only cluster overlap** - logged as a potential match for manual review; never auto-merged. Two candidates named Priya Sharma at different companies are different people.

**Field gaps in sample output (documented, not bugs):**

- years_experience: populated only when a source explicitly states a number (Priya Sharma: 5.0 from recruiter notes). Null for all others; never computed from date arithmetic.
- location.region: always null; none of the four implemented source types provide a sub-national administrative division.
- headline: populated from GitHub bio or ATS title when present; null otherwise. Never invented.

---

## Deliberate Descoping

- **LinkedIn** - no public API without a paid partnership; scraping violates their Terms of Service.
- **Resume PDF/DOCX** - reliable prose-to-structure extraction is an NLP sub-problem; a brittle regex parser would be dishonest to ship.
- **Scale optimisations** - at the assignment test size, the current approach is fine. At production scale, email-domain blocking before Union-Find would be the next step.

*Sources implemented: Recruiter CSV + ATS JSON (structured) | GitHub API + Recruiter Notes (unstructured) - 4 of 6 options, at least one from each group.*

---

## Sample Canonical Output Snippet

Below is a trimmed example of a resolved candidate profile (Priya Sharma) in default output format:

```json
{
  "candidate_id": "c45e94f3809063d4",
  "full_name": "Priya Sharma",
  "emails": [
    "priya.sharma@techcorp.in",
    "priya.s.personal@gmail.com"
  ],
  "phones": [
    "+919876543210"
  ],
  "location": {
    "city": "Bengaluru",
    "region": null,
    "country": "IN"
  },
  "headline": null,
  "skills": [
    {
      "name": "AWS",
      "confidence": 0.805,
      "sources": ["ats_json", "recruiter_notes"]
    },
    {
      "name": "Docker",
      "confidence": 0.805,
      "sources": ["ats_json", "recruiter_notes"]
    }
  ],
  "years_experience": 5.0,
  "overall_confidence": 0.8819,
  "provenance": [
    {
      "field": "emails",
      "source": "ats_json",
      "method": "direct_field"
    }
  ]
}
```

