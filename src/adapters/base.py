"""
Base adapter — abstract interface for all source adapters.

Every source adapter inherits from BaseAdapter and implements extract().
This is the adapter pattern: each adapter knows one source intimately and
maps its native fields onto canonical field names. Nothing gets normalized
or merged at this stage — that happens in Layer 2.
"""

from abc import ABC, abstractmethod
from typing import List
import logging

from src.models.evidence import EvidenceRecord

logger = logging.getLogger(__name__)


class BaseAdapter(ABC):
    """Abstract base class for source adapters."""

    SOURCE_NAME: str = "unknown"
    """Identifier for this source type, used in provenance tracking."""

    @abstractmethod
    def extract(self, source_path: str) -> List[EvidenceRecord]:
        """
        Extract evidence records from the given source.
        
        Args:
            source_path: Path to the source file or URL/identifier.
            
        Returns:
            List of EvidenceRecord objects, each tagged with this adapter's
            SOURCE_NAME and the extraction method used.
            
        Raises:
            Never — a failing source must be caught internally and logged,
            returning an empty list rather than crashing the pipeline.
        """
        pass

    def _safe_extract(self, source_path: str) -> List[EvidenceRecord]:
        """
        Wrapper that catches all exceptions and returns empty list on failure.
        This ensures one bad source never crashes the batch.
        """
        try:
            return self.extract(source_path)
        except Exception as e:
            logger.warning(
                f"[{self.SOURCE_NAME}] Failed to extract from {source_path!r}: {e}"
            )
            return []
