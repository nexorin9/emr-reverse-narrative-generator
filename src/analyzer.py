"""
完整分析流程编排器
将解析器、时间线构建器、逆向叙事生成器、差异分析引擎整合为完整分析流程
"""

import time
import uuid
from datetime import datetime
from typing import Optional, Callable, Any

from .models import (
    AnalysisReport,
    MedicalRecord,
    Timeline,
    ReverseNarrative,
    DiffResult,
)
from .parser import parse_medical_record
from .timeline import TimelineBuilder, build_timeline_from_events
from .reverse_narrative import ReverseNarrativeGenerator
from .diff_engine import DiffEngine
from .cache import (
    get_cache_manager,
    CacheManager,
    get_metrics,
    track_performance,
    PerformanceMetrics,
)


class ValidationError(Exception):
    """输入验证错误"""
    pass


class EMRAnalyzer:
    """
    病历逆向叙事分析器

    整合解析器、时间线构建器、逆向叙事生成器、差异分析引擎，
    提供完整的病历分析流程。支持缓存和批处理优化。
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: str = "gpt-4",
        temperature: float = 0.7,
        use_mock: bool = True,
        cache_size: int = 100,
        enable_cache: bool = True,
        enable_metrics: bool = True,
    ):
        """
        初始化分析器

        Args:
            api_key: OpenAI API密钥
            model_name: 使用的模型名称
            temperature: 生成温度参数
            use_mock: 是否使用模拟模式（API不可用时自动启用）
            cache_size: 缓存大小
            enable_cache: 是否启用缓存
            enable_metrics: 是否启用性能指标追踪
        """
        self.api_key = api_key
        self.model_name = model_name
        self.temperature = temperature
        self.use_mock = use_mock
        self.enable_cache = enable_cache
        self.enable_metrics = enable_metrics

        # 初始化缓存管理器
        self._cache_manager = get_cache_manager(cache_size=cache_size) if enable_cache else None

        # 初始化各组件
        self.reverse_generator = ReverseNarrativeGenerator(
            api_key=api_key,
            model_name=model_name,
            temperature=temperature,
        )
        self.diff_engine = DiffEngine(use_mock=use_mock)

    def get_metrics(self) -> Optional[PerformanceMetrics]:
        """
        获取性能指标

        Returns:
            PerformanceMetrics对象，如果未启用则返回None
        """
        if self.enable_metrics:
            # 总是返回全局性能指标（即使缓存被禁用）
            return get_metrics()
        return None

    def get_cache_stats(self) -> dict:
        """
        获取缓存统计信息

        Returns:
            缓存统计字典
        """
        if self._cache_manager:
            return self._cache_manager.get_cache_stats()
        return {}

    def clear_cache(self) -> None:
        """清空所有缓存"""
        if self._cache_manager:
            self._cache_manager.clear_all_cache()

    def _validate_input(self, text: str) -> None:
        """
        验证输入文本

        Args:
            text: 输入的病历文本

        Raises:
            ValidationError: 当输入无效时
        """
        if not text:
            raise ValidationError("病历文本不能为空")

        if not isinstance(text, str):
            raise ValidationError("病历文本必须是字符串类型")

        # 检查文本长度
        if len(text.strip()) < 10:
            raise ValidationError("病历文本长度不足（至少需要10个字符）")

        # 检查是否为有效的中文病历文本（包含基本关键词）
        basic_keywords = ["入院", "诊断", "出院", "患者", "治疗"]
        has_keyword = any(kw in text for kw in basic_keywords)
        if not has_keyword:
            raise ValidationError("病历文本缺少基本关键词（入院、诊断、出院、患者、治疗）")

    def _generate_suggestions(
        self,
        record: MedicalRecord,
        timeline: Timeline,
        reverse_narrative: ReverseNarrative,
        diff_result: DiffResult,
    ) -> list[str]:
        """
        根据分析结果生成综合建议

        Args:
            record: 原始病历
            timeline: 时间线
            reverse_narrative: 逆向叙事
            diff_result: 差异结果

        Returns:
            建议列表
        """
        suggestions = []

        # 基于遗漏线索生成建议
        high_conf_omissions = diff_result.get_high_confidence_omissions(0.7)
        if high_conf_omissions:
            suggestions.append(f"发现 {len(high_conf_omissions)} 条高置信度遗漏线索，建议重点关注")

            # 按类别分组建议
            by_category = {}
            for omission in high_conf_omissions:
                cat = omission.category if omission.category else "general"
                if cat not in by_category:
                    by_category[cat] = []
                by_category[cat].append(omission)

            for category, omissions in by_category.items():
                if category == "用药":
                    suggestions.append("用药遗漏：建议核查用药记录完整性，包括药物名称、剂量、途径、时间")
                elif category == "检验":
                    suggestions.append("检验遗漏：建议补充相关检验结果记录或说明")
                elif category == "诊断":
                    suggestions.append("诊断相关：建议完善诊断依据和鉴别诊断记录")
                elif category == "时间线":
                    suggestions.append("时间线相关：建议核查时间节点记录的完整性")
                elif category == "操作":
                    suggestions.append("操作相关：建议补充手术/操作记录")

        # 基于逆向叙事置信度生成建议
        if reverse_narrative.confidence < 0.5:
            suggestions.append("逆向叙事置信度较低，建议人工复核时间线和诊断依据")
        elif reverse_narrative.confidence >= 0.8:
            suggestions.append("逆向叙事置信度较高，分析结果可靠性较好")

        # 基于出院结局生成建议
        if record.discharge_outcome in ["未愈", "死亡"]:
            suggestions.append("患者结局不理想，建议进行专项质控审查")

        # 基于时间线事件数量生成建议
        event_count = len(timeline.events) if timeline else 0
        if event_count < 5:
            suggestions.append("时间线事件较少，可能存在记录遗漏或时间线不完整")

        # 基于诊断生成建议
        if record.diagnosis:
            if "待查" in record.diagnosis or "不明" in record.diagnosis:
                suggestions.append("诊断存在不确定性，建议进一步明确诊断")

        # 如果没有任何建议，提供一个默认建议
        if not suggestions:
            suggestions.append("病历分析未发现明显异常，建议常规归档")

        return suggestions

    def analyze_medical_record(self, record_text: str) -> AnalysisReport:
        """
        分析单条病历（带缓存）

        Args:
            record_text: 原始病历文本

        Returns:
            AnalysisReport: 完整分析报告

        Raises:
            ValidationError: 当输入验证失败时
        """
        start_time = time.time()

        # Step 0: 检查缓存
        if self.enable_cache and self._cache_manager:
            cached_report = self._cache_manager.get_cached_report(record_text)
            if cached_report is not None:
                # 返回缓存结果（重新计算处理时间）
                cached_report.processing_time = time.time() - start_time
                # 追踪缓存命中
                if self.enable_metrics:
                    metrics = get_metrics()
                    metrics.report_cache_hits += 1
                return cached_report

        # 追踪缓存未命中
        if self.enable_metrics:
            metrics = get_metrics()
            metrics.report_cache_misses += 1

        # Step 1: 验证输入
        self._validate_input(record_text)

        # Step 2: 解析病历文本
        record = parse_medical_record(record_text)

        # Step 3: 构建时间线
        timeline_builder = TimelineBuilder(events=record.events)
        timeline = timeline_builder.to_timeline()

        # Step 4: 生成逆向叙事
        outcome = record.discharge_outcome or "好转"  # 默认结局
        reverse_narrative = self.reverse_generator.generate(
            diagnosis=record.diagnosis,
            outcome=outcome,
            timeline=timeline,
        )

        # Step 5: 差异分析
        diff_result = self.diff_engine.analyze(
            original_text=record.original_text,
            reverse_narrative=reverse_narrative,
            timeline=timeline,
        )

        # Step 6: 生成建议
        suggestions = self._generate_suggestions(
            record=record,
            timeline=timeline,
            reverse_narrative=reverse_narrative,
            diff_result=diff_result,
        )

        # 计算处理时间
        processing_time = time.time() - start_time

        # 追踪报告生成时间
        if self.enable_metrics:
            metrics = get_metrics()
            metrics.report_total_time += processing_time
            metrics.report_call_count += 1

        # 生成报告ID
        report_id = str(uuid.uuid4())[:8]

        # 构建分析报告
        report = AnalysisReport(
            record=record,
            timeline=timeline,
            reverse_narrative=reverse_narrative,
            diff_result=diff_result,
            suggestions=suggestions,
            processing_time=processing_time,
            report_id=report_id,
            created_at=datetime.now(),
        )

        # Step 7: 写入缓存
        if self.enable_cache and self._cache_manager:
            self._cache_manager.set_cached_report(record_text, report)

        return report

    def analyze_medical_record_batch(
        self,
        records: list[str],
        batch_size: Optional[int] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> list[AnalysisReport]:
        """
        批量分析病历（带批处理优化）

        Args:
            records: 病历文本列表
            batch_size: 批处理大小（可选，默认使用配置）
            progress_callback: 进度回调函数，接收(current, total)

        Returns:
            AnalysisReport列表

        Raises:
            ValidationError: 当输入验证失败时
        """
        if not records:
            raise ValidationError("病历列表不能为空")

        reports = []
        total = len(records)

        # 批处理优化：每批处理后记录进度
        for i, record_text in enumerate(records):
            try:
                report = self.analyze_medical_record(record_text)
                reports.append(report)
            except Exception as e:
                # 单条病历分析失败不影响整体，继续处理下一条
                # 创建一个错误报告
                error_report = AnalysisReport(
                    record=MedicalRecord(
                        patient_id=f"ERROR_{i}",
                        admission_time=datetime.now(),
                        discharge_time=datetime.now(),
                        diagnosis="",
                        original_text=record_text,
                    ),
                    timeline=Timeline(events=[]),
                    reverse_narrative=ReverseNarrative(
                        generated_text="",
                        confidence=0.0,
                    ),
                    diff_result=DiffResult(
                        omissions=[],
                        overall_confidence=0.0,
                    ),
                    suggestions=[f"分析失败: {str(e)}"],
                    processing_time=0.0,
                    report_id=f"ERROR_{i}",
                    created_at=datetime.now(),
                )
                reports.append(error_report)

            # 调用进度回调
            if progress_callback:
                progress_callback(i + 1, total)

        return reports

    def analyze_medical_record_with_config(
        self,
        record_text: str,
        config: dict,
    ) -> AnalysisReport:
        """
        使用自定义配置分析病历

        Args:
            record_text: 原始病历文本
            config: 配置字典，可包含：
                - use_mock: 是否使用模拟模式
                - min_text_length: 最小文本长度
                - include_raw_analysis: 是否包含原始分析结果

        Returns:
            AnalysisReport: 完整分析报告
        """
        # 应用配置
        if "use_mock" in config:
            self.use_mock = config["use_mock"]
            self.diff_engine.use_mock = config["use_mock"]

        if "min_text_length" in config:
            min_length = config["min_text_length"]
            if len(record_text.strip()) < min_length:
                raise ValidationError(f"病历文本长度不足（至少需要{min_length}个字符）")

        # 执行分析
        return self.analyze_medical_record(record_text)


def create_analyzer(
    api_key: Optional[str] = None,
    model_name: str = "gpt-4",
    temperature: float = 0.7,
    use_mock: bool = True,
    cache_size: int = 100,
    enable_cache: bool = True,
    enable_metrics: bool = True,
) -> EMRAnalyzer:
    """
    创建分析器的便捷函数

    Args:
        api_key: OpenAI API密钥
        model_name: 使用的模型名称
        temperature: 生成温度参数
        use_mock: 是否使用模拟模式
        cache_size: 缓存大小
        enable_cache: 是否启用缓存
        enable_metrics: 是否启用性能指标追踪

    Returns:
        EMRAnalyzer实例
    """
    return EMRAnalyzer(
        api_key=api_key,
        model_name=model_name,
        temperature=temperature,
        use_mock=use_mock,
        cache_size=cache_size,
        enable_cache=enable_cache,
        enable_metrics=enable_metrics,
    )