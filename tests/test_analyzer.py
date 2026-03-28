"""
test_analyzer.py - 分析器单元测试
"""

import pytest
from datetime import datetime

from src.analyzer import EMRAnalyzer, create_analyzer, ValidationError
from src.models import MedicalRecord, Timeline, ReverseNarrative, DiffResult, AnalysisReport


class TestEMRAnalyzer:
    """EMRAnalyzer类测试"""

    def test_init_default(self):
        """测试默认初始化"""
        analyzer = EMRAnalyzer()

        assert analyzer.api_key is None
        assert analyzer.use_mock is True
        assert analyzer.model_name == "gpt-4"

    def test_init_with_config(self):
        """测试带配置初始化"""
        analyzer = EMRAnalyzer(
            api_key="test-key",
            model_name="gpt-3.5-turbo",
            temperature=0.5,
            use_mock=False,
        )

        assert analyzer.api_key == "test-key"
        assert analyzer.model_name == "gpt-3.5-turbo"
        assert analyzer.temperature == 0.5
        assert analyzer.use_mock is False

    def test_validate_input_empty(self):
        """测试空输入验证"""
        analyzer = EMRAnalyzer()

        with pytest.raises(ValidationError) as exc_info:
            analyzer._validate_input("")

        assert "不能为空" in str(exc_info.value)

    def test_validate_input_too_short(self):
        """测试过短输入验证"""
        analyzer = EMRAnalyzer()

        with pytest.raises(ValidationError) as exc_info:
            analyzer._validate_input("太短")

        assert "长度不足" in str(exc_info.value)

    def test_validate_input_no_keywords(self):
        """测试缺少关键词输入验证"""
        analyzer = EMRAnalyzer()

        with pytest.raises(ValidationError) as exc_info:
            analyzer._validate_input("这是一段没有任何医疗关键词的普通文本内容")

        assert "缺少基本关键词" in str(exc_info.value)

    def test_validate_input_valid(self):
        """测试有效输入验证"""
        analyzer = EMRAnalyzer()

        # 不应该抛出异常
        analyzer._validate_input("患者因咳嗽入院，诊断为支气管炎，治疗后出院。")

    def test_validate_input_whitespace(self):
        """测试空白字符输入验证"""
        analyzer = EMRAnalyzer()

        with pytest.raises(ValidationError):
            analyzer._validate_input("       ")

    def test_analyze_medical_record_basic(self):
        """测试基本病历分析"""
        analyzer = EMRAnalyzer(use_mock=True)

        record_text = """
        患者ID：TEST001
        入院时间：2024年01月15日10时
        出院时间：2024年01月22日10时
        科室：内科

        主诉：咳嗽咳痰3天，发热2天。

        入院诊断：急性支气管炎

        诊疗经过：
        入院后完善检查，血常规示白细胞升高，考虑细菌感染，予以抗感染治疗。

        出院诊断：急性支气管炎

        出院情况：治愈

        住院天数：7天
        """

        report = analyzer.analyze_medical_record(record_text)

        assert isinstance(report, AnalysisReport)
        assert report.record is not None
        assert report.timeline is not None
        assert report.reverse_narrative is not None
        assert report.diff_result is not None
        assert len(report.suggestions) > 0
        assert report.report_id is not None

    def test_analyze_medical_record_with_minimal_text(self):
        """测试最小长度病历分析"""
        analyzer = EMRAnalyzer(use_mock=True)

        # 刚好满足最小长度要求，且包含基本关键词
        minimal_text = "患者入院，诊断支气管炎，治疗后出院。患者治愈。"

        report = analyzer.analyze_medical_record(minimal_text)

        assert isinstance(report, AnalysisReport)

    def test_analyze_medical_record_batch(self):
        """测试批量病历分析"""
        analyzer = EMRAnalyzer(use_mock=True)

        records = [
            """
            患者ID：TEST001
            入院诊断：急性支气管炎
            出院情况：治愈
            患者因咳嗽入院，诊断支气管炎，治疗后出院。
            """,
            """
            患者ID：TEST002
            入院诊断：肺炎
            出院情况：好转
            患者因发热入院，诊断肺炎，治疗后好转出院。
            """,
        ]

        reports = analyzer.analyze_medical_record_batch(records)

        assert len(reports) == 2
        assert all(isinstance(r, AnalysisReport) for r in reports)

    def test_analyze_medical_record_batch_empty(self):
        """测试空批量分析"""
        analyzer = EMRAnalyzer(use_mock=True)

        with pytest.raises(ValidationError) as exc_info:
            analyzer.analyze_medical_record_batch([])

        assert "不能为空" in str(exc_info.value)

    def test_analyze_medical_record_batch_partial_failure(self):
        """测试批量分析部分失败"""
        analyzer = EMRAnalyzer(use_mock=True)

        records = [
            """
            患者ID：TEST001
            入院诊断：支气管炎
            出院情况：治愈
            患者因咳嗽入院，治疗后出院。
            """,
            "无效的病历文本",  # 会导致验证失败
        ]

        reports = analyzer.analyze_medical_record_batch(records)

        assert len(reports) == 2
        # 第二个报告应该是错误报告
        assert "ERROR" in reports[1].report_id

    def test_analyze_medical_record_with_config(self):
        """测试使用自定义配置分析"""
        analyzer = EMRAnalyzer(use_mock=True)

        record_text = """
        患者ID：TEST001
        入院诊断：支气管炎
        出院情况：治愈
        患者因咳嗽入院，诊断支气管炎，治疗后出院。
        """

        config = {
            "use_mock": True,
            "min_text_length": 20,
        }

        report = analyzer.analyze_medical_record_with_config(record_text, config)

        assert isinstance(report, AnalysisReport)

    def test_analyze_medical_record_with_config_too_short(self):
        """测试配置指定文本过短"""
        analyzer = EMRAnalyzer(use_mock=True)

        record_text = "太短"

        config = {
            "min_text_length": 50,
        }

        with pytest.raises(ValidationError) as exc_info:
            analyzer.analyze_medical_record_with_config(record_text, config)

        assert "长度不足" in str(exc_info.value)


class TestGenerateSuggestions:
    """建议生成测试"""

    def test_generate_suggestions_high_confidence_omissions(self):
        """测试高置信度遗漏的建议生成"""
        from src.models import OmissionDetail, DiffResult, ReverseNarrative

        analyzer = EMRAnalyzer(use_mock=True)

        record = MedicalRecord(
            patient_id="TEST",
            admission_time=datetime.now(),
            discharge_time=datetime.now(),
            diagnosis="支气管炎",
            discharge_outcome="治愈",
        )

        timeline = Timeline(events=[])

        reverse_narrative = ReverseNarrative(
            generated_text="测试",
            confidence=0.7,
        )

        diff_result = DiffResult(
            omissions=[
                OmissionDetail(description="遗漏1", confidence=0.8, category="用药"),
                OmissionDetail(description="遗漏2", confidence=0.75, category="用药"),
            ],
            overall_confidence=0.7,
        )

        suggestions = analyzer._generate_suggestions(
            record, timeline, reverse_narrative, diff_result
        )

        assert len(suggestions) > 0
        assert any("高置信度" in s for s in suggestions)

    def test_generate_suggestions_low_confidence_reverse(self):
        """测试低置信度逆向叙事的建议"""
        analyzer = EMRAnalyzer(use_mock=True)

        record = MedicalRecord(
            patient_id="TEST",
            admission_time=datetime.now(),
            discharge_time=datetime.now(),
            diagnosis="支气管炎",
            discharge_outcome="治愈",
        )

        timeline = Timeline(events=[])

        reverse_narrative = ReverseNarrative(
            generated_text="测试",
            confidence=0.3,  # 低置信度
        )

        diff_result = DiffResult(
            omissions=[],
            overall_confidence=0.3,
        )

        suggestions = analyzer._generate_suggestions(
            record, timeline, reverse_narrative, diff_result
        )

        assert any("置信度较低" in s for s in suggestions)

    def test_generate_suggestions_poor_outcome(self):
        """测试不良出院结局的建议"""
        analyzer = EMRAnalyzer(use_mock=True)

        record = MedicalRecord(
            patient_id="TEST",
            admission_time=datetime.now(),
            discharge_time=datetime.now(),
            diagnosis="肺炎",
            discharge_outcome="死亡",  # 不良结局
        )

        timeline = Timeline(events=[])

        reverse_narrative = ReverseNarrative(
            generated_text="测试",
            confidence=0.7,
        )

        diff_result = DiffResult(
            omissions=[],
            overall_confidence=0.7,
        )

        suggestions = analyzer._generate_suggestions(
            record, timeline, reverse_narrative, diff_result
        )

        assert any("专项质控" in s for s in suggestions)

    def test_generate_suggestions_few_events(self):
        """测试事件较少时的建议"""
        analyzer = EMRAnalyzer(use_mock=True)

        record = MedicalRecord(
            patient_id="TEST",
            admission_time=datetime.now(),
            discharge_time=datetime.now(),
            diagnosis="支气管炎",
            discharge_outcome="治愈",
        )

        timeline = Timeline(events=[])  # 无事件

        reverse_narrative = ReverseNarrative(
            generated_text="测试",
            confidence=0.7,
        )

        diff_result = DiffResult(
            omissions=[],
            overall_confidence=0.7,
        )

        suggestions = analyzer._generate_suggestions(
            record, timeline, reverse_narrative, diff_result
        )

        assert any("事件较少" in s or "遗漏" in s for s in suggestions)

    def test_generate_suggestions_uncertain_diagnosis(self):
        """测试不确定诊断的建议"""
        analyzer = EMRAnalyzer(use_mock=True)

        record = MedicalRecord(
            patient_id="TEST",
            admission_time=datetime.now(),
            discharge_time=datetime.now(),
            diagnosis="发热待查",  # 不确定诊断
            discharge_outcome="好转",
        )

        timeline = Timeline(events=[])

        reverse_narrative = ReverseNarrative(
            generated_text="测试",
            confidence=0.7,
        )

        diff_result = DiffResult(
            omissions=[],
            overall_confidence=0.7,
        )

        suggestions = analyzer._generate_suggestions(
            record, timeline, reverse_narrative, diff_result
        )

        assert any("不确定性" in s or "待查" in s for s in suggestions)


class TestCreateAnalyzer:
    """create_analyzer便捷函数测试"""

    def test_create_analyzer_default(self):
        """测试默认创建分析器"""
        analyzer = create_analyzer()

        assert isinstance(analyzer, EMRAnalyzer)
        assert analyzer.use_mock is True

    def test_create_analyzer_with_api_key(self):
        """测试带API密钥创建分析器"""
        analyzer = create_analyzer(
            api_key="test-key",
            model_name="gpt-3.5-turbo",
            temperature=0.5,
            use_mock=False,
        )

        assert analyzer.api_key == "test-key"
        assert analyzer.use_mock is False


class TestAnalysisReport:
    """AnalysisReport类测试"""

    def test_report_to_dict(self):
        """测试报告转字典"""
        from src.models import AnalysisReport, MedicalRecord, Timeline, ReverseNarrative, DiffResult

        record = MedicalRecord(
            patient_id="TEST",
            admission_time=datetime.now(),
            discharge_time=datetime.now(),
            diagnosis="支气管炎",
        )

        timeline = Timeline(events=[])
        reverse_narrative = ReverseNarrative(generated_text="test", confidence=0.5)
        diff_result = DiffResult(omissions=[], overall_confidence=0.5)

        report = AnalysisReport(
            record=record,
            timeline=timeline,
            reverse_narrative=reverse_narrative,
            diff_result=diff_result,
            suggestions=["建议1"],
            processing_time=1.5,
            report_id="TEST123",
        )

        report_dict = report.to_dict()

        assert "record" in report_dict
        assert "timeline" in report_dict
        assert "reverse_narrative" in report_dict
        assert "diff_result" in report_dict
        assert "suggestions" in report_dict
        assert "processing_time" in report_dict
        assert "report_id" in report_dict
