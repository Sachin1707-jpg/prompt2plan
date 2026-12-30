from collections import OrderedDict
import hashlib
import logging
from threading import Lock

from app.ai.gemini_client import GeminiClient
from app.ai.output_parser import AIAnalysisPayload, parse_and_validate_ai_output
from app.ai.prompts import SYSTEM_INSTRUCTION, build_analysis_prompt
from app.config import settings
from app.models.response import AnalyzeResponse

logger = logging.getLogger(__name__)


class BriefAnalyzer:
    """Orchestrates prompt creation, Gemini invocation, validation, and response caching."""

    def __init__(
        self,
        client: GeminiClient | None = None,
        *,
        cache_max_size: int | None = None,
    ) -> None:
        self._client = client or GeminiClient()
        self._cache_max_size = (
            cache_max_size if cache_max_size is not None else settings.ai_cache_max_size
        )
        self._cache: OrderedDict[str, AnalyzeResponse] = OrderedDict()
        self._lock = Lock()

    def _cache_key(self, project_request: str) -> str:
        digest = hashlib.sha256(
            f"{self._client.model}::{project_request}".encode("utf-8")
        ).hexdigest()
        return digest

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def analyze(self, project_request: str) -> AnalyzeResponse:
        cache_key = self._cache_key(project_request)
        if self._cache_max_size > 0:
            with self._lock:
                cached = self._cache.get(cache_key)
                if cached is not None:
                    self._cache.move_to_end(cache_key)
                    logger.info("Returning cached AI analysis for identical request.")
                    return cached.model_copy(deep=True)

        prompt = build_analysis_prompt(project_request)
        raw_json = self._client.generate_structured_json(
            prompt=prompt,
            system_instruction=SYSTEM_INSTRUCTION,
            json_schema=AIAnalysisPayload.model_json_schema(),
        )
        result = parse_and_validate_ai_output(raw_json, project_request)

        if self._cache_max_size > 0:
            with self._lock:
                self._cache[cache_key] = result.model_copy(deep=True)
                self._cache.move_to_end(cache_key)
                while len(self._cache) > self._cache_max_size:
                    self._cache.popitem(last=False)

        return result


_default_analyzer = BriefAnalyzer()


def analyze_with_ai(project_request: str) -> AnalyzeResponse:
    """Analyze a client request using the configured singleton BriefAnalyzer."""
    return _default_analyzer.analyze(project_request)
