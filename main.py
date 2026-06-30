"""
Multi-Source Candidate Data Transformer — CLI Entry Point

Usage:
    python main.py --sources data/sample/ --config config/default_config.json --output data/output/

This tool ingests candidate data from multiple sources (CSV, ATS JSON,
GitHub API, Recruiter Notes), normalizes it, resolves identities, merges
into golden records, and projects output through a configurable schema.

See README.md for full documentation.
"""

import argparse
import json
import logging
import os
import sys
from typing import List

from src.models.evidence import EvidenceRecord
from src.models.canonical import CanonicalProfile
from src.adapters.csv_adapter import CSVAdapter
from src.adapters.ats_json_adapter import ATSJsonAdapter
from src.adapters.github_adapter import GitHubAdapter
from src.adapters.recruiter_notes_adapter import RecruiterNotesAdapter
from src.engine.normalizer import normalize_evidence
from src.engine.identity_resolver import resolve_identities
from src.engine.merger import merge_cluster
from src.projection.projector import load_config, project_profile, ProjectionError
from src.projection.validator import validate_output

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def discover_sources(sources_dir: str) -> dict[str, str]:
    """
    Auto-discover source files in a directory by extension and structure.
    
    Returns:
        Dict mapping source type → file path.
    """
    discovered: dict[str, str] = {}

    if not os.path.isdir(sources_dir):
        logger.error(f"Sources directory not found: {sources_dir}")
        return discovered

    for item in os.listdir(sources_dir):
        full_path = os.path.join(sources_dir, item)

        if item.endswith(".csv"):
            discovered["csv"] = full_path
            logger.info(f"Discovered CSV source: {item}")

        elif item.endswith(".json"):
            discovered["ats_json"] = full_path
            logger.info(f"Discovered ATS JSON source: {item}")

        elif item == "github_urls.txt":
            discovered["github"] = full_path
            logger.info(f"Discovered GitHub URLs: {item}")

        elif item == "recruiter_notes" and os.path.isdir(full_path):
            discovered["notes"] = full_path
            logger.info(f"Discovered recruiter notes directory: {item}")

        elif item.endswith(".txt") and item != "github_urls.txt":
            # Could be a standalone recruiter note
            if "notes" not in discovered:
                discovered["notes"] = full_path
                logger.info(f"Discovered recruiter note: {item}")

    return discovered


def extract_all(sources: dict[str, str]) -> List[EvidenceRecord]:
    """Run all source adapters and collect evidence."""
    all_evidence: List[EvidenceRecord] = []

    adapters = {
        "csv": CSVAdapter(),
        "ats_json": ATSJsonAdapter(),
        "github": GitHubAdapter(),
        "notes": RecruiterNotesAdapter(),
    }

    for source_type, path in sources.items():
        adapter = adapters.get(source_type)
        if adapter:
            evidence = adapter._safe_extract(path)
            all_evidence.extend(evidence)
            logger.info(f"  → {source_type}: {len(evidence)} evidence records")
        else:
            logger.warning(f"No adapter for source type: {source_type}")

    return all_evidence


def run_pipeline(
    sources_dir: str,
    config_path: str,
    output_path: str | None = None,
) -> list[dict]:
    """
    Run the full pipeline end-to-end.
    
    1. Discover and extract from sources (Layer 1)
    2. Normalize → resolve identities → merge → confidence (Layer 2)
    3. Project through config → validate (Layer 3)
    """
    logger.info("=" * 60)
    logger.info("Multi-Source Candidate Data Transformer")
    logger.info("=" * 60)

    # --- Layer 1: Discover and Extract ---
    logger.info("\n📥 Layer 1: Source Discovery & Extraction")
    sources = discover_sources(sources_dir)
    if not sources:
        logger.error("No sources found! Check the sources directory.")
        return []

    all_evidence = extract_all(sources)
    logger.info(f"Total evidence records: {len(all_evidence)}")

    if not all_evidence:
        logger.warning("No evidence extracted from any source.")
        return []

    # --- Layer 2: Canonical Engine ---
    logger.info("\n⚙️  Layer 2: Canonical Engine")

    # Step 1: Normalize
    logger.info("  Normalizing evidence...")
    all_evidence = normalize_evidence(all_evidence)

    # Step 2: Identity Resolution
    logger.info("  Resolving identities...")
    clusters = resolve_identities(all_evidence)
    logger.info(f"  Found {len(clusters)} candidate(s)")

    # Step 3: Merge → Golden Records
    logger.info("  Building golden records...")
    profiles: list[CanonicalProfile] = []
    for i, cluster in enumerate(clusters):
        try:
            profile = merge_cluster(cluster)
            profiles.append(profile)
            logger.info(
                f"  ✓ Candidate {i+1}: {profile.full_name} "
                f"(confidence: {profile.overall_confidence:.2f})"
            )
        except Exception as e:
            logger.error(f"  ✗ Failed to merge cluster {i+1}: {e}")

    # --- Layer 3: Projection ---
    logger.info(f"\n📤 Layer 3: Projection (config: {config_path})")
    config = load_config(config_path)

    results: list[dict] = []
    for profile in profiles:
        try:
            projected = project_profile(profile, config)

            # Validate output
            errors = validate_output(projected, config)
            if errors:
                logger.warning(
                    f"  ⚠ Validation warnings for {profile.full_name}: {errors}"
                )

            results.append(projected)
            logger.info(f"  ✓ Projected: {profile.full_name}")

        except ProjectionError as e:
            logger.error(f"  ✗ Projection failed for {profile.full_name}: {e}")
        except Exception as e:
            logger.error(f"  ✗ Unexpected error projecting {profile.full_name}: {e}")

    # --- Output ---
    output_json = json.dumps(results, indent=2, ensure_ascii=False, default=str)

    if output_path:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(output_json)
        logger.info(f"\n💾 Output written to: {output_path}")
    else:
        print("\n" + "=" * 60)
        print("OUTPUT:")
        print("=" * 60)
        print(output_json)

    logger.info(f"\n✅ Pipeline complete. {len(results)} candidate(s) processed.")
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Multi-Source Candidate Data Transformer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Default config, output to stdout:
  python main.py --sources data/sample/

  # Custom config, output to file:
  python main.py --sources data/sample/ --config config/custom_config.json --output data/output/result.json

  # Specify individual sources:
  python main.py --csv data/sample/recruiter_export.csv --github data/sample/github_urls.txt
        """,
    )

    parser.add_argument(
        "--sources", "-s",
        help="Directory containing source files (auto-discovered by type)",
    )
    parser.add_argument(
        "--config", "-c",
        default="config/default_config.json",
        help="Path to the projection config JSON (default: config/default_config.json)",
    )
    parser.add_argument(
        "--output", "-o",
        help="Path to write the output JSON file (default: stdout)",
    )
    parser.add_argument(
        "--csv",
        help="Path to recruiter CSV file (overrides auto-discovery)",
    )
    parser.add_argument(
        "--ats-json",
        help="Path to ATS JSON file (overrides auto-discovery)",
    )
    parser.add_argument(
        "--github",
        help="Path to GitHub URLs file (overrides auto-discovery)",
    )
    parser.add_argument(
        "--notes",
        help="Path to recruiter notes file or directory (overrides auto-discovery)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable debug logging",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Build sources dict
    if args.sources:
        sources_dir = args.sources
    else:
        # Build from individual flags
        sources_dir = None

    if sources_dir:
        run_pipeline(sources_dir, args.config, args.output)
    else:
        # Manual source specification
        sources: dict[str, str] = {}
        if args.csv:
            sources["csv"] = args.csv
        if args.ats_json:
            sources["ats_json"] = args.ats_json
        if args.github:
            sources["github"] = args.github
        if args.notes:
            sources["notes"] = args.notes

        if not sources:
            parser.error("No sources specified. Use --sources or individual source flags.")

        # Use extract_all directly
        all_evidence = extract_all(sources)
        if not all_evidence:
            logger.error("No evidence extracted.")
            sys.exit(1)

        # Run pipeline manually
        all_evidence = normalize_evidence(all_evidence)
        clusters = resolve_identities(all_evidence)
        profiles = [merge_cluster(c) for c in clusters]

        config = load_config(args.config)
        results = []
        for profile in profiles:
            try:
                projected = project_profile(profile, config)
                validate_output(projected, config)
                results.append(projected)
            except ProjectionError as e:
                logger.error(f"Projection failed for {profile.full_name}: {e}")

        output_json = json.dumps(results, indent=2, ensure_ascii=False, default=str)
        if args.output:
            os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(output_json)
            logger.info(f"Output written to: {args.output}")
        else:
            print(output_json)


if __name__ == "__main__":
    main()
