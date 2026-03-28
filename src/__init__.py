"""
EMR Reverse Narrative Generator - 病历逆向叙事生成器
"""

from .models import (
    EventType,
    EventSource,
    ConfidenceLevel,
    ClinicalEvent,
    MedicalRecord,
    Timeline,
    ReverseNarrative,
    OmissionDetail,
    DiffResult,
    AnalysisReport,
    from_dict_to_clinical_event,
    from_dict_to_medical_record,
)

from .timeline import (
    TimelineBuilder,
    TimelineVisualization,
    build_timeline_from_events,
)

from .diff_engine import DiffEngine

from .analyzer import (
    EMRAnalyzer,
    ValidationError,
    create_analyzer,
)

from .cli import (
    main as cli_main,
    add_arguments,
    load_records_from_csv,
    load_records_from_json,
    save_report,
    run_batch_analysis,
    print_summary,
)

from .api import (
    create_app,
    app,
    AnalyzeRequest,
    BatchAnalyzeRequest,
    AnalyzeResponse,
    BatchAnalyzeResponse,
    HealthResponse,
    ErrorResponse,
    ParseError,
    LLMError,
    RequestLoggingMiddleware,
)

from .prompts import (
    REVERSE_NARRATIVE_TEMPLATE,
    DIFF_ANALYSIS_TEMPLATE,
    CLAIM_EXTRACTION_TEMPLATE,
    validate_prompt_template,
    render_prompt,
    get_template_variables,
    has_template_variable,
    PromptValidationError,
    render_reverse_narrative_prompt,
    render_diff_analysis_prompt,
    render_claim_extraction_prompt,
    PromptTemplateRegistry,
    get_registry,
)

from .confidence import (
    ConfidenceScorer,
    create_confidence_scorer,
    score_omission,
)

from .exporters import (
    export_report,
    JSONExporter,
    HTMLExporter,
    MarkdownExporter,
)

from .config import (
    Config,
    load_config,
    get_config,
    reset_config,
    validate_config,
    APIConfig,
    get_api_config,
    is_mock_mode,
)

from .cache import (
    LRUCache,
    CacheManager,
    PerformanceMetrics,
    get_metrics,
    reset_metrics,
    get_cache_manager,
    reset_cache_manager,
    track_performance,
    batch_process,
    BatchProcessor,
)

__all__ = [
    "EventType",
    "EventSource",
    "ConfidenceLevel",
    "ClinicalEvent",
    "MedicalRecord",
    "Timeline",
    "ReverseNarrative",
    "OmissionDetail",
    "DiffResult",
    "AnalysisReport",
    "from_dict_to_clinical_event",
    "from_dict_to_medical_record",
    "TimelineBuilder",
    "TimelineVisualization",
    "build_timeline_from_events",
    "DiffEngine",
    "EMRAnalyzer",
    "ValidationError",
    "create_analyzer",
    "cli_main",
    "add_arguments",
    "load_records_from_csv",
    "load_records_from_json",
    "save_report",
    "run_batch_analysis",
    "print_summary",
    "create_app",
    "app",
    "AnalyzeRequest",
    "BatchAnalyzeRequest",
    "AnalyzeResponse",
    "BatchAnalyzeResponse",
    "HealthResponse",
    "ErrorResponse",
    "ParseError",
    "LLMError",
    "RequestLoggingMiddleware",
    # prompts module
    "REVERSE_NARRATIVE_TEMPLATE",
    "DIFF_ANALYSIS_TEMPLATE",
    "CLAIM_EXTRACTION_TEMPLATE",
    "validate_prompt_template",
    "render_prompt",
    "get_template_variables",
    "has_template_variable",
    "PromptValidationError",
    "render_reverse_narrative_prompt",
    "render_diff_analysis_prompt",
    "render_claim_extraction_prompt",
    "PromptTemplateRegistry",
    "get_registry",
    # confidence module
    "ConfidenceScorer",
    "create_confidence_scorer",
    "score_omission",
    # exporters module
    "export_report",
    "JSONExporter",
    "HTMLExporter",
    "MarkdownExporter",
    # config module
    "Config",
    "load_config",
    "get_config",
    "reset_config",
    "validate_config",
    "APIConfig",
    "get_api_config",
    "is_mock_mode",
    # cache module
    "LRUCache",
    "CacheManager",
    "PerformanceMetrics",
    "get_metrics",
    "reset_metrics",
    "get_cache_manager",
    "reset_cache_manager",
    "track_performance",
    "batch_process",
    "BatchProcessor",
]
