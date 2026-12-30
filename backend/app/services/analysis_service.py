from app.ai.analyzer import analyze_with_ai
from app.models.response import AnalyzeResponse


def analyze_project_request(project_request: str) -> AnalyzeResponse:
    """Run live AI requirement analysis for a validated project request."""
    return analyze_with_ai(project_request)
