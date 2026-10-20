from report_generator.context import service as contexts
from report_generator.report.schemas import Report
from report_generator.sections.phase_01_overview import service as phase_01_overview


def build(context_id: str) -> Report:
    """Runs the phases on a processed context and saves the report state after each one."""
    context = contexts.get_context(context_id)
    if context is None or not context.documents:
        raise ValueError(f"context {context_id} has no processed documents")
    overview = phase_01_overview.build(context.documents)
    report = Report(footer=overview.title, overview=overview)
    contexts.update(context_id, report_state_json=report.model_dump_json())
    return report
