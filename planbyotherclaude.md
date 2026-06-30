# Eightfold Engineering Intern Assignment: Working Brief and Build Plan

Prepared for: Manjunath Patil (please confirm the exact legal name and the email address used on the Eightfold application before these are used in the Step 1 PDF filename, since the filename format itself is part of what gets graded)

Role: Engineering Intern, Eightfold AI, July to December 2026, Bengaluru

Status: assignment received, due 1 July 2026, 10:00 am IST, hard deadline, no extensions

This file is meant to be handed to a coding agent as the full source of truth for the build. It contains the assignment content as given, the two open questions answered, research grounding from how production systems solve this same class of problem, the full technical plan, an expanded edge case list, and a deliverables checklist. No implementation code is included on purpose. This is the thinking and the spec, not the build itself.

## 0. Two things to confirm before the build starts

1. Exact full legal name and the email address to use in the Step 1 PDF filename (FullName_Email_Eightfold.pdf).
2. Whether the Box folder or the Google Form actually contains separate sample input files (sample CSV, sample GitHub URLs, and so on). Both Step 1 and Step 2 of the brief reference "the sample inputs provided" as something distinct from the instructions document itself. If no such files exist anywhere, that is worth one explicit line in the README stating that assumption, and a synthetic sample set should be built instead.

## 1. Where this stands in the process

Round 1, resume screening: shortlisted.

Round 2, an AI run interview: an AI bot presented two DSA questions. The answer had to be typed out, then the AI asked follow up questions about the code itself, including time complexity, space complexity, why that approach and not another, and what made the chosen method suitable, among other probing questions.

Round 3, this assignment: an email arrived from eightfoldassignment@eightfold.ai on Monday 29 June at 19:51 IST, subject line "Eightfold - Engineering Intern (Jul-Dec 2026) - Assignment Due On 1st July 2026 - 10:00 am". The email states the mailbox is unmonitored, no further queries will be answered, no extension requests will be entertained, and that shortlisted candidates from this round will be told by the end of the week about interviews the following week.

## 2. The assignment, as given

The transcription below is taken from screenshots of the assignment PDF and reproduced as closely as possible to the original wording and structure, organized under the original headers. Treat the original PDF or Box document as the source of truth if anything here looks ambiguous. One spot is flagged below where the screenshot was not perfectly clean.

### Title
Eightfold Engineering Intern (Jul-Dec 2026) - Assignment
Multi-Source Candidate Data Transformer

### The Problem
Eightfold ingests candidate information from many places at once. Downstream products need one clean, canonical profile per candidate: a fixed set of fields, normalized formats, deduplicated across sources, and a record of where each value came from and how confident we are in it. Wrong-but-confident is worse than honestly-empty, because a bad value silently pollutes hiring decisions. Your job is to build the transformer that turns the messy inputs into that one trustworthy profile.

### Inputs (Source Types)
The source types fall into two groups. You must handle at least one source from each group, structured source and unstructured source. Any source may be missing, empty, or malformed, and the same person may appear in several sources with conflicting values.

Structured sources, pick at least one:
- Recruiter CSV export, structured rows (name, email, phone, current_company, title).
- ATS JSON blob, semi-structured, with its own field names that do NOT match ours.

Unstructured sources, pick at least one:
- GitHub profile URL, a public REST/GraphQL API is available (name, bio, repos, languages).
- LinkedIn profile URL, profile fields (name, headline, experience, education).
- Resume file(s), PDF / DOCX prose.
- Recruiter notes (.txt), free text.

### Default output schema
This is a starting point, yours to refine. The canonical profile has one fixed set of fields:

| Field | Type / shape | Notes |
|---|---|---|
| candidate_id | string | |
| full_name | string | |
| emails | string[] | |
| phones | string[] | E.164 format |
| location | { city, region, country } | country: ISO-3166 alpha-2 |
| links | { linkedin, github, portfolio, other[] } | |
| headline | string or null | |
| years_experience | number or null | |
| skills | [ { name, confidence, sources[] } ] | canonical skill names |
| experience | [ { company, title, start, end, summary } ] | dates as YYYY-MM |
| education | [ { institution, degree, field, end_year } ] | |
| provenance | [ { field, source, method } ] | where each value came from |
| overall_confidence | number | |

### Required twist, configurable output
On top of the default schema, the pipeline must accept a runtime config that reshapes the output, same engine, no code changes. The config can:
- Select a subset of fields to include.
- Rename or remap a field from a canonical path (the "from" key).
- Set per-field normalization (for example E.164 for phones, canonical for skills).
- Toggle provenance and confidence on or off.
- Choose what to do when a value is missing: null, omit, or error.

Keep a clean separation between the internal canonical record and a projection layer, and validate the result against the requested schema.

Example config as transcribed from the screenshot (the "primary_email" entry appears to list "type" twice, which may simply be a small artifact of the original document rather than something to silently correct; worth a quick check against the actual source PDF before treating this as exact):

```
{
  "fields": [
    { "path": "full_name", "type": "string", "required": true },
    { "path": "primary_email", "type": "string", "from": "emails[0]", "required": true },
    { "path": "phone", "from": "phones[0]", "type": "string", "normalize": "E164" },
    { "path": "skills", "from": "skills[].name", "type": "string[]", "normalize": "canonical" }
  ],
  "include_confidence": true,
  "on_missing": "null"
}
```

### Input / output surface (UI or CLI)
Provide a thin way to feed inputs in and view the result, either a small command line tool (point it at the input files and a config, print or write the JSON) or a minimal UI that shows the final profile. This is intentionally lower priority: a clean CLI is completely sufficient, and a basic input/output view is enough if the UI route is taken. Do not spend time on polish here, the engine, correctness, and reasoning matter far more. Mention in the README how to run whichever surface is built.

### Constraints
- Deterministic and explainable: same inputs produce the same output, every field traceable to a source and a method.
- Robust: a missing or garbage source must not crash the run, unknown values become null, never invented.
- Scale: reasonable on thousands of candidates.

### Step 1, Technical Design, one page, no code
Before writing code, produce a single page that frames the problem and the plan. This is where the thinking shows. Reference the problem statement as needed.

The one pager should cover:
- A pipeline or step breakdown (something like detect, extract, normalize, merge, confidence, project to output, validate). This is just a dummy pipeline, be creative and build your own.
- The canonical output schema and the normalized formats chosen (dates, phones, country, and so on).
- The merge or conflict resolution policy (match keys, how a winner is picked) and how confidence is assigned.
- How the runtime custom output config is handled (projection plus validation).
- Three to five edge cases and how they are handled, and what would deliberately be left out under time pressure.

Deliverable: a one page document (PDF) named FullName_Email_Eightfold.pdf

### Step 2, Implementation, working code
Build it. Implement the design from Step 1. Work against the same problem statement and the sample inputs provided.

The implementation should:
- Run end to end on the provided sample inputs and emit schema valid JSON for the default schema and at least one custom config.
- Cover at least two source types, at least one structured and one unstructured (one from each group above).
- Normalize correctly (dates, phones at minimum); skills are canonicalized.
- Merge across sources into one record, with provenance and confidence populated.
- Validate output before returning it; degrade gracefully on a missing or garbage source.
- Expose a thin input/output surface, a CLI or a minimal UI (lower priority, a CLI is fine).
- Optional: include a couple of tests or a gold profile comparison, ideally one that covers an edge case.

Deliverable: a runnable public GitHub repo link, source, a README with exact run steps, the produced output, tests, and a short demo video link (about two minutes). Note assumptions and anything descoped.

### Submission Guidelines
Language and tools: use any language and libraries you like. AI assistants are allowed but you own every line and must be able to explain and defend it. They are evaluating judgment, not typing speed.

What to submit: a one page design document (PDF) plus a runnable public GitHub repo with a README (how to run it), the output it produced on the sample inputs, and tests, plus a short demo video.

Demo video: a short screen recording (about two minutes) in which you run the pipeline end to end on the sample inputs, show the default output and at least one custom config output, and briefly talk through one design decision you are proud of and one edge case you handled. They use it to see the working system and hear the reasoning in your own words.

How they evaluate: the submission is reviewed in two passes, first the Stage 1 design, then the Stage 2 project. They look for a correct, working core, the right approach for each part of the problem with clear reasoning, honest handling of edge cases and scope, and a design that can be explained. A strong partial solution with sharp reasoning is a great outcome.

## 3. The two open questions, answered

Are third party libraries and tools allowed?

Yes, stated outright, no ambiguity. It is right there under Submission Guidelines, Language and tools: any language and any libraries are explicitly fine, and AI assistant use is explicitly fine too, with the one condition that every line must be something the candidate can personally explain and defend. There is no risk in reaching for a well established library. If anything, reaching for the right standard tool instead of hand rolling something fragile (phone parsing by regex, for example) is itself a signal of good judgment, and judgment over typing speed is the exact thing they say they are grading.

What does that mean in practice for this build? See section 5 for the specific library recommendations and the reasoning behind each one.

## 4. How production systems solve this exact problem

This assignment is, field for field, the textbook problem that the data engineering world calls Master Data Management, building a "golden record." It is worth borrowing that field's established vocabulary and proven patterns instead of inventing the approach from a blank page.

Golden record and survivorship. In MDM practice, a golden record is the single, trusted, merged version of an entity built through a pipeline of matching, merging, survivorship, and validation. Survivorship rules decide which value wins when sources disagree. A detail worth carrying directly into this build: in mature MDM systems, survivorship operates at the field level, not the whole record level, meaning different sources can each win for different fields of the very same person, one source can be the trusted answer for contact details while a different source is the trusted answer for skills. That maps cleanly onto the schema here, which already separates fields like emails, skills, and experience that plausibly come from different best sources.

Evidence versus golden record. A pattern worth adopting directly: raw extracted values are treated as evidence and are never edited in place, while the golden record is always recomputed from that evidence plus the survivorship rules. This is what makes a pipeline explainable and deterministic at the same time, nothing is silently overwritten, every value can be traced back to exactly what produced it, which lines up precisely with the provenance requirement in the schema.

Entity resolution and record linkage. The academic and industry term for "is this the same person across these records" is entity resolution or record linkage. The standard hybrid strategy is deterministic matching on a strong identifier first (an exact match on a normalized email, for instance), layered with probabilistic or fuzzy matching as a weaker secondary signal for everything else. The classic statistical framework behind probabilistic record linkage is the Fellegi-Sunter model, which scores how much agreement or disagreement across several fields contributes to the likelihood that two records describe the same entity. For the scale constraint in this brief, reasonable on thousands of candidates, production entity resolution systems avoid comparing every record against every other record, which gets slow fast, using a technique called blocking: grouping records by a cheap key first (an email domain, the first letters of a surname) and only doing the expensive comparison within a block. At the size this assignment will actually be tested at, a simple approach is completely fine, but naming blocking in the design doc as the next step if volume grew is a low cost way to show awareness of where a naive approach starts to break.

Phone normalization. Google ships its own production library for exactly this, called libphonenumber, used inside Android and other Google products. The Python port, the phonenumbers package, parses a number, validates it, and formats it to E.164 in a few lines, and explicitly requires a default region to be supplied when a number has no country code, which maps directly onto a documented assumption this build needs anyway, see section 6. Writing a custom regex based phone parser here would mean reinventing a famously hard problem that a free, battle tested library already solves correctly.

Skill canonicalization. Real recruiting and workforce platforms map raw skill mentions onto a small set of canonical names using a public or commercial skills taxonomy, the two most cited public ones being ESCO, the European Skills, Competences, Qualifications and Occupations taxonomy, and O*NET, the United States Department of Labor equivalent, with commercial taxonomies like Lightcast also common. The underlying technique in all of them is the same idea this build needs at a much smaller scale: an alias table that maps variant spellings to one canonical display name, JS, ECMAScript, and ES6 all collapsing to JavaScript, for example. For this assignment, a small hand built alias dictionary following that exact pattern is the right sized version of the same idea, and the design doc should say so plainly, that this is a deliberately scoped down version of a known, larger pattern, not a missing feature.

## 5. Recommended tooling, and why each one

Given libraries are explicitly allowed and explicitly rewarded when chosen well, here is the short list worth using, each picked because reinventing it would burn time without demonstrating anything extra:

- phonenumbers, the Python port of Google libphonenumber, for all phone parsing, validation, and E.164 formatting.
- jsonschema, the standard Python JSON Schema validator, for the output validation step, since the assignment text itself says to "validate the result against the requested schema," which is precisely what a schema validator library is for.
- requests, or the standard library urllib if a fully dependency free build is preferred, for the GitHub REST API calls.
- pytest for the test suite, since it is the default expectation for Python tests and keeps the test file short and readable.
- argparse from the standard library for the CLI, no need for a heavier CLI framework given how thin this surface is meant to stay.

Everything else, the source adapters, the normalization rules, the merge and survivorship logic, the projection engine, is genuinely original design work for the candidate to do, and should be hand written, since that is the part being evaluated.

## 6. Architecture: three layers

Layer 1, source adapters, raw evidence. One adapter per source type. Each adapter knows that one source intimately and has its own fixed internal map from that source's native field names onto the canonical field names. This is exactly where the ATS JSON problem described in the brief gets solved, its own field names that do NOT match ours, and it is solved once per source type, not at runtime, since it is about understanding a fixed external system rather than a user preference. Nothing gets normalized here, nothing gets merged here, every value extracted is tagged with which source it came from and how it was extracted, a direct CSV column, an API field, a regex match against free text, and so on.

Layer 2, the canonical engine, the golden record. This is where normalization, identity resolution, survivorship merging, and confidence scoring happen, in that order, and it is the part of the system that must be fully deterministic and explainable. Output of this layer is the one canonical record per candidate, matching the default schema.

Layer 3, projection, the configurable output, this is the required twist. Takes the golden record from Layer 2 plus a runtime config and reshapes it: field selection, renaming through the "from" path, per-field normalization overrides, provenance and confidence toggling, and missing value handling. This layer never touches or mutates the golden record, it only reads from it and produces a new, separate structure, then validates that structure against a schema generated from the config itself.

Keeping these three layers genuinely separate, separate functions or modules, not just separate sections of one big function, is the cleanest way to satisfy "keep a clean separation between your internal canonical record and a projection layer" while also making the system easy to test and easy to explain on camera in the demo video.

## 7. The pipeline, step by step

1. Load and detect. Read each input, identify its source type. If a file is missing, unreadable, or malformed, catch that, log a clear warning, and continue with whatever sources did load. One bad source never stops the run.
2. Extract, Layer 1. Each source adapter pulls out whatever raw fields it can find and tags each value with its source name and extraction method. Nothing is dropped at this stage, even a value that looks wrong is kept as evidence and flagged, not silently discarded.
3. Normalize. Every raw value is independently cleaned into its canonical shape: phone numbers into E.164 through phonenumbers with the documented default region; dates into YYYY-MM; skill names through the canonical alias lookup; emails lowercased and trimmed; country set to an ISO-3166 alpha-2 code only when it can be confidently derived, otherwise left null rather than guessed. A value that fails to normalize, an unparseable phone string for instance, stays visible in the evidence layer but becomes null in the normalized field, it is never dropped from the audit trail and never silently coerced into something that looks plausible.
4. Identity resolution. Group every normalized piece of evidence, across every source and across every row within a source, into per-candidate clusters. Match key priority: first, an exact match on normalized email; second, if no email match exists, an exact match on normalized E.164 phone; third, matching full name together with the same current company, used only as a weak signal to flag a possible match, never used on its own to silently merge two records. The reasoning behind that last rule matters and should be stated plainly in the design doc: a false split, the same person left as two separate unmerged records, is a recoverable problem later. A false merge, two different people fused into one profile because they happen to share a common name, is far more damaging in a hiring context and is much harder to notice after the fact. The system should be conservative and prefer leaving two records unmerged over wrongly merging them. This is the exact same wrong-but-confident-is-worse-than-honestly-empty principle from the brief, applied one level up, to identity, not just to individual fields.
5. Survivorship and merge, build the golden record. For each cluster, build one canonical record, field by field. List type fields, emails, phones, skills, links.other, take the union of everything seen, deduplicated. Scalar fields, full_name, headline, location, a single current role, pick one winning value using a source trust table, see section 8, with the losing values preserved in provenance rather than thrown away. Ties are broken by a fixed, deterministic rule, most complete value wins, then alphabetical by source name as a last resort, so the same input always produces the same output regardless of the order sources happened to load in.
6. Confidence scoring. Per field confidence combines a source trust weight with an extraction certainty, a value read directly from a structured field scores higher than one parsed or inferred from free text, and gets boosted when more than one independent source agrees on the same normalized value. Confidence is bounded between 0 and 1, with the meaning of each band stated explicitly in the design doc rather than left as an arbitrary number: something close to 1 means a direct, corroborated, structured value; something around 0.5 means a single, weaker, unstructured source; anything that could not be determined at all is simply null rather than scored at 0, since a 0 would imply a confident wrong answer, exactly what the brief warns against. overall_confidence is an importance weighted average across the fields that are actually populated, with identity fields like email and name weighted more heavily than something like headline.
7. Validate, internal. The golden record is checked against its own schema before being handed to Layer 3, so projection always starts from a known good shape.
8. Project, Layer 3. Apply the runtime config: select fields, resolve each "from" path against the golden record, including array level paths like skills[].name, meaning map this one subfield across every element of the array, apply any per-field normalize override, toggle provenance and confidence, and apply the missing value behavior.
9. Validate, output. The projected result is checked against a schema built dynamically from the config itself, required fields, expected types, before it is returned or written. A failure here is caught and reported for that one candidate only, it never aborts the whole batch run, which is the same robustness principle from the brief applied to the output side instead of just the input side.

## 8. Canonical schema decisions to state explicitly in the design doc

- Dates: ISO partial date, YYYY-MM. A role description that says present, current, or ongoing maps to end equals null with that meaning preserved, never a guessed end date.
- Phones: E.164 through phonenumbers. Default region assumption when no country code is present and no other location signal exists: IN, since this entire process is Bengaluru based. This is a documented assumption, not a silent guess, and the provenance method for such a number should say so explicitly, something like assumed_default_region, so it reads differently from a number that arrived with an explicit country code already attached.
- Country: ISO-3166 alpha-2, set only when it can be confidently derived from a structured field or an unambiguous City, Country style string. Left null otherwise, deliberately, rather than inferred indirectly from something like a phone country code, to keep the never-invent rule strict. A looser version of this rule is possible, allowing a phone derived country as a separate, lower confidence method, and is a reasonable judgment call either way, but the strict version is the safer default given the deadline.
- Emails: lowercased, trimmed, deduplicated.
- Skills: lowercased and passed through the canonical alias lookup table before being deduplicated, each retaining its own confidence and a list of every source that mentioned it, so JS seen in a GitHub repo language and JavaScript seen in a recruiter note collapse into one skill entry that lists both sources.
- Ordering of list fields, the detail that is easy to miss: the example config uses emails[0] as the source for primary_email. That means index 0 is being treated as the primary one, so array order is meaningful, not arbitrary. emails[] and phones[] need a deterministic sort rule, recommendation: highest per-value confidence first, alphabetical as a tiebreak, so that primary_email resolves to the same value on every run with the same inputs. This only becomes obvious from reading the example config closely, the prose description alone does not spell it out, and it is exactly the kind of detail worth calling out by name in the design doc as evidence of careful reading.

## 9. The projection and config layer, in more detail

- The "from" key needs to resolve three shapes of path: a plain field name, a dot path into a nested object such as location.city, and an array mapping path such as skills[].name, meaning extract that one subfield from every element.
- on_missing has three genuinely different behaviors to implement faithfully: null, the key is present in the output with a null value; omit, the key is absent from the output entirely; and error, a clear, reported failure for that field.
- A conflict the brief does not spell out, worth resolving explicitly and stating the resolution in the design doc: what happens when a field is marked required true and on_missing is set to omit at the same time. Recommendation: required wins, and that combination becomes an error rather than a silent omission, since silently dropping a field the config just called mandatory would itself be a confidently wrong output, the same failure mode this whole assignment is built to avoid. Stating a clear answer to a conflict the spec itself leaves open is exactly the kind of judgment call a one page design doc is meant to surface.
- Validation at the output stage should be generated dynamically from the config, building the expected shape from each field entry's type and required flag, so that adding a brand new config never requires touching pipeline code, only the config file, which is the whole point of same engine, no code changes.

## 10. Source choice for this submission, and what is being left out on purpose

Build fully: the recruiter CSV export, structured, and a GitHub profile through the public REST API, unstructured. That satisfies at least one from each group with two genuinely complete, well tested paths rather than five shallow ones.

Left out, with the reasoning for each stated plainly in the README and the design doc:

- LinkedIn: there is no public, terms compliant API for arbitrary profile data without an official partnership. Doing this properly means either paid official access or scraping that risks violating LinkedIn's terms of service, neither of which is reasonable to build in this window.
- Resume parsing, PDF or DOCX: turning prose into structured fields reliably is its own large, fuzzy natural language problem. Shipping a brittle regex based parser and presenting it as done would be worse than being honest that it is descoped.
- ATS JSON: conceptually the same shape of problem as the CSV, structured, just different field names, descoped specifically because two well built source adapters under this deadline beat three partially built ones. Because Layer 1 is an adapter pattern, adding a third structured source adapter later is a small, contained addition, not a redesign, and the design doc should say that plainly.

An honest consequence worth stating up front rather than discovering during the demo recording: with only the CSV and GitHub sources in play, fields like years_experience, education, and most of experience, beyond a single current role entry seeded from the CSV company and title fields, will legitimately come out null or sparse in the sample output, because neither chosen source actually supplies employment history or education data. That is not a bug to hide, it is the direct, honest result of the scope decision, and the design doc should say so in exactly that language, since it is the same honestly-empty-beats-confidently-wrong principle from the brief, just applied to the scope of the whole submission rather than to one field.

## 11. Edge cases, the full list

1. A source file is missing, empty, unreadable, or malformed. The run skips that source with a logged warning and continues, it never crashes the whole batch.
2. The same person appears as separate records with conflicting values, for example two CSV rows sharing one email but listing two different job titles. Identity resolution clusters them by email, survivorship picks a winning title using the trust and tie-break policy from section 7, and the losing value is preserved in provenance rather than deleted.
3. A phone number has no country code and no other location signal. The documented default region assumption, IN, is applied, and the provenance method for that field is tagged distinctly from a number that arrived with an explicit country code already present.
4. A GitHub lookup fails, and it can fail in two genuinely different ways that deserve two different tags. An HTTP 404 means the user truly does not exist, so the GitHub sourced fields are null with method not_found. An HTTP 403 from the unauthenticated GitHub REST API rate limit, capped around sixty requests per hour, means the data might exist, the run simply could not check right now, so it is tagged lookup_unavailable instead, a meaningfully different situation from not_found.
5. GitHub location data is free text with no fixed format. A live check against the public octocat test account, a stable, public, zero privacy concern profile well suited for a demo, confirmed this directly: its location field returns as a bare city string, San Francisco, with no country attached at all, and both email and bio came back null. The rule that follows: never guess a country out of a bare city string, store whatever string is given as is and leave country null unless the text unambiguously matches a City, Country pattern.
6. The same source contains a literal duplicate, for example a recruiter pastes one row twice by accident. Identical normalized values from the same source collapse into one piece of evidence and are not double counted toward confidence.
7. Non-Latin characters or encoding noise appear in the CSV, which is plausible for a Bengaluru based pipeline. Names are Unicode-normalized rather than stripped, mangled, or treated as a crash condition.
8. CSV headers are inconsistent, Email versus email versus E-mail, stray leading or trailing whitespace. Columns are read by normalized header name, not by position, and reasonable header variants are tolerated.
9. The CSV has unexpected extra columns, or is missing a column the design expected entirely. Extra columns are ignored. A genuinely missing column simply contributes no evidence for that field, which is a different situation from a malformed value in a column that does exist, and the design doc should draw that distinction explicitly.
10. years_experience is not directly present as a field in either chosen source. It is treated explicitly as a derived field, computed from the experience array's date ranges with overlapping concurrent roles not double counted, rather than something extracted directly from any one source. With only CSV and GitHub in scope for this submission, it will correctly come out null in the demo output, and that is stated as a deliberate, documented consequence of the scope decision in section 10, not an oversight.
11. A validation failure happens on the output side for one single candidate, for example a config marks a field required and errors on missing, and that one candidate genuinely has nothing for it. Only that candidate record fails, with a clear reported reason, the whole batch run continues for everyone else. This is the same robustness principle as edge case 1, just applied to the output side instead of the input side, and the design doc should explicitly draw that connection rather than treating them as two unrelated requirements.
12. The example config itself implies that array index 0 means primary, emails[0] used as the source for primary_email. Without a deterministic ordering rule for emails[] and phones[], the same input could non-deterministically resolve to a different primary value across separate runs, which would quietly violate the explicit determinism constraint. This is covered already in section 8 but is repeated here because it is the single easiest detail in the entire brief to miss on a first read.

## 12. What needs to be explainable out loud, with no notes

AI assistance is explicitly allowed, but the brief is explicit that the candidate owns and must defend every line, and the demo video itself requires narrating one design decision and one edge case in the candidate's own words. Worth rehearsing before recording, without looking anything up:

- Why identity resolution is email-first, and why name-only matching is deliberately banned from auto-merging.
- The source trust table, and why the CSV outranks GitHub for contact fields but GitHub outranks the CSV for skills and headline.
- The confidence formula, in plain spoken language, not as a remembered code snippet.
- Why the phone default region is IN, and where that assumption is documented.
- Why exactly two sources were built and the other three were cut, in one sentence each.
- The primary array ordering point from section 8, since it is the single most easily missed detail in the whole brief, and being able to explain it unprompted is a strong signal on its own.

## 13. Deliverables checklist, mapped to exactly what was asked

Step 1: a one page PDF, no code, named FullName_Email_Eightfold.pdf, confirm the exact name and email before this is generated, covering the five bullets listed under "Your one-pager should cover" in section 2.

Step 2: a public GitHub repository containing the source code, a README with exact run steps, the actual produced output committed into the repo, both a default schema run and at least one custom config run, a couple of tests with at least one covering an edge case, and a short, roughly two minute demo video linked from the README that shows both outputs running and narrates one decision and one edge case.

## 14. Suggested order of work given the deadline

1. Lock the content of the design doc first. It is graded as its own pass and does not depend on a single line of code existing yet.
2. Build Layer 1, the two source adapters, and Layer 2, normalize, identity resolution, survivorship, confidence, against a small synthetic sample set, and get a correct default schema JSON output.
3. Build Layer 3, the config driven projection, against that same golden record, and prove at least one custom config produces correctly reshaped output.
4. Write two or three tests, including the email based duplicate merge case from edge case 2 and one robustness case such as a missing source file.
5. Write the README and commit the produced sample outputs.
6. Record the demo video last, once the run is stable, so the narration matches exactly what is on screen.
7. Generate the PDF from the now locked design doc content.