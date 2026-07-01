# Multi-Source Candidate Data Transformer — Technical Design

**Manjunath Patil** | manjunathpatil3155@gmail.com
Eightfold AI Engineering Intern (Jul–Dec 2026)

---

## Section 1: Pipeline Architecture

```
[ Raw Sources: CSV, ATS JSON, GitHub API, Recruiter Notes ]
                        |  raw files
                        v
         +-----------------------------+
         |  LAYER 1 -- INGEST          |
         |  One adapter per source.    |
         |  _safe_extract() wraps all. |
         |  Bad source -> [] not crash.|
         +-----------------------------+
                        |  EvidenceRecord objects (source, method, field, raw_value)
                        v
         +-----------------------------+
         |  LAYER 2 -- CANONICAL ENGINE|
         |  1. Normalize               |
         |  2. Identity Resolution     |
         |  3. Survivorship Merge      |
         |  4. Confidence Scoring      |
         +-----------------------------+
                        |  CanonicalProfile (golden record)
                        v
         +-----------------------------+
         |  LAYER 3 -- PROJECTION      |
         |  Runtime config reshapes    |
         |  output. No code changes.   |
         |  Validate before return.    |
         +-----------------------------+
                        |  Projected JSON (validated)
                        v
```

---

## Section 2: Normalization Rules

- **phones**: Parsed to E.164 via Google's phonenumbers library. If no country code, defaults to region IN; tagged as `assumed_default_region` in provenance.
- **dates**: Normalized to YYYY-MM or YYYY (year-only, never inflated to January). "present" or "current" maps to null (active status).
- **skills**: Alias resolution (~100 mapping keys: e.g. js/es6 -> JavaScript, k8s -> Kubernetes). Unknowns title-cased and passed through.
- **emails**: Lowercased and trimmed. Sorted by confidence descending, guaranteeing emails[0] is always the highest-confidence email.
- **country**: ISO-3166 alpha-2. Set only from structured fields or clear "City, CC" pattern. Never guessed from a city name.
- **candidate_id**: SHA-256 of sorted(emails) + normalized_name. Fallback adds source keys (GitHub usernames, ATS IDs) for email-less candidates to prevent collisions.

---

## Section 3: Source Trust and Survivorship

**Survivorship operates field-level (MDM golden record pattern). Different sources win for different fields of the same candidate.**

- **Name and contact**: CSV (0.90) -> ATS (0.85) -> GitHub (0.70) -> Notes (0.60)
- **Skills**: GitHub (0.90) -> ATS (0.70) -> CSV (0.60) -> Notes (0.50)
- **Headline / Title**: ATS (0.85) -> CSV (0.80) -> GitHub (0.80) -> Notes (0.50)

- **List fields** (emails, phones, skills): union of all unique evidence, sorted by descending field confidence.
- **Scalar fields**: highest trust wins. Tie-break: most complete value, then alphabetical source name for determinism.

---

## Section 4: Confidence Formula

`field_confidence = source_trust x extraction_certainty x agreement_boost`

- **extraction_certainty**: 1.0 direct field, 0.7 regex/parsed, 0.5 inferred.
- **agreement_boost**: min(1.0, 0.85 + 0.15 x agreeing source count).
- **overall_confidence**: weighted mean based on field importance (name=3, email=3, phone=2, skills=2, headline=1, location=1).
- **Bands**: 0.85–1.0 High | 0.60–0.84 Medium | 0.30–0.59 Low | null = unknown.

---

## Section 5: Configurable Output (The Required Twist)

Layer 3 reads a runtime JSON config. Same pipeline engine, zero code changes. Supports field selection, renaming/remapping via `from` path, four path shapes (plain, dot, array-index like `emails[0]`, array-map like `skills[].name`), custom normalization, and missing value policy (null, omit, or error).

**Critical rule**: `required: true` + `on_missing: 'omit'` raises a **ProjectionError**. Silently dropping a required field is itself a "confidently wrong" failure mode which this pipeline is built to prevent.

---

## Section 6: Edge Cases Handled

1. **Missing or corrupt source**: safe extraction catches all exceptions, logs warning, returns `[]`. One bad source never crashes the batch.
2. **Same person, conflicting values**: email-first Union-Find clustering. Field survivorship wins, and losing values are preserved in the provenance audit trail.
3. **GitHub API failures**: 404 -> `not_found`; 403 with zero rate-limit-remaining -> `rate_limited`, non-zero -> `forbidden`; 429 -> `rate_limited`; 401 -> `auth_required` (logs token hint). Robustly continues.
4. **Name-only overlap**: logged as `potential_match` for review, never auto-merged. Fusing two candidates of the same name is a catastrophic hiring failure.

---

## Section 7: Deliberate Descoping

- **LinkedIn**: No public API without partnership; scraping violates ToS.
- **Resume PDF/DOCX**: Prose-to-structure parsing is a distinct NLP problem; shipping a brittle parser is dishonest.
- **Scale**: Email-domain blocking before clustering is documented for production volume; O(n²) is fine at assignment test scale.

---

## Section 8: Verification & Testing

- **72 Test Cases**: 27 normalizer tests, 11 edge case tests, and 34 hard stress cases.
- **Determinism**: Assures byte-identical output serialization for same inputs (no random IDs or non-deterministic structures).
- **Garbage Isolation**: Verified crash-free execution on malformed, binary, or structured-mismatch source files.
- **Validation**: Assures structural compliance via Pydantic canonical models and dynamic runtime schema checks.

---

**Sources:** Recruiter CSV + ATS JSON (structured) | GitHub API + Recruiter Notes (unstructured) — 4 of 6 options, >=1 from each required group.
**Constraints:** deterministic (same inputs -> byte-identical output, verified by test), robust (zero crashes on garbage inputs), explainable (every field traceable to source and method in provenance).
