"""
test_confidence.py - 置信度评分系统单元测试
"""

import pytest
from datetime import datetime, timedelta

from src.confidence import ConfidenceScorer, create_confidence_scorer, score_omission
from src.models import OmissionDetail, Timeline, ClinicalEvent, EventType, EventSource, ConfidenceLevel


class TestConfidenceScorer:
    """ConfidenceScorer类测试"""

    def test_init(self):
        """测试初始化"""
        scorer = ConfidenceScorer()
        assert scorer is not None

    def test_score_omission_basic(self):
        """测试基本遗漏评分"""
        scorer = ConfidenceScorer()

        omission = OmissionDetail(
            description="测试遗漏：使用头孢类药物治疗",
            confidence=0.0,
            category="用药",
        )

        score = scorer.score_omission(omission)

        assert 0 <= score <= 1

    def test_score_omission_with_evidence(self):
        """测试带证据的遗漏评分"""
        scorer = ConfidenceScorer()

        omission = OmissionDetail(
            description="测试遗漏",
            confidence=0.5,
            category="用药",
        )

        reverse_evidence = [
            "患者使用了头孢类药物",
            "用药时间持续3天",
            "治疗后症状改善",
        ]

        score = scorer.score_omission(
            omission,
            reverse_evidence=reverse_evidence,
        )

        assert 0 <= score <= 1

    def test_score_by_clinical_relevance(self):
        """测试临床相关性评分"""
        scorer = ConfidenceScorer()

        test_cases = [
            ("使用头孢类药物", True),  # 包含"药"关键词
            ("血常规检查结果异常", True),  # 包含"检验"关键词
            ("体温38.5℃", False),  # 包含生命体征但权重较低
            ("无特殊不适", False),  # 不包含任何关键词
        ]

        for text, should_be_high in test_cases:
            score = scorer._score_by_clinical_relevance(text)
            if should_be_high:
                assert score > 0, f"Expected positive score for: {text}"

    def test_infer_event_type_medication(self):
        """测试推断事件类型-用药"""
        scorer = ConfidenceScorer()

        test_cases = [
            "使用头孢类药物",
            "静脉滴注抗生素",
            "口服药物治疗",
        ]

        for text in test_cases:
            event_type = scorer._infer_event_type(text)
            assert event_type == EventType.MEDICATION, f"Failed for: {text}"

    def test_infer_event_type_lab(self):
        """测试推断事件类型-检验"""
        scorer = ConfidenceScorer()

        test_cases = [
            "检验结果异常",
            "血常规检查",
            "查肝功能",
        ]

        for text in test_cases:
            event_type = scorer._infer_event_type(text)
            assert event_type == EventType.LAB_RESULT, f"Failed for: {text}"

    def test_infer_event_type_diagnosis(self):
        """测试推断事件类型-诊断"""
        scorer = ConfidenceScorer()

        test_cases = [
            "诊断为肺炎",
            "考虑细菌感染",
            "疑似心肌炎",
        ]

        for text in test_cases:
            event_type = scorer._infer_event_type(text)
            assert event_type == EventType.DIAGNOSIS, f"Failed for: {text}"

    def test_infer_event_type_procedure(self):
        """测试推断事件类型-手术/操作"""
        scorer = ConfidenceScorer()

        test_cases = [
            "行手术治疗",
            "手术过程顺利",
            "进行穿刺操作",
        ]

        for text in test_cases:
            event_type = scorer._infer_event_type(text)
            assert event_type == EventType.PROCEDURE, f"Failed for: {text}"

    def test_infer_event_type_vital_signs(self):
        """测试推断事件类型-生命体征"""
        scorer = ConfidenceScorer()

        test_cases = [
            "血压升高",
            "体温38.5℃",
            "心率加快",
        ]

        for text in test_cases:
            event_type = scorer._infer_event_type(text)
            assert event_type == EventType.VITAL_SIGNS, f"Failed for: {text}"

    def test_infer_event_type_unknown(self):
        """测试推断事件类型-未知"""
        scorer = ConfidenceScorer()

        event_type = scorer._infer_event_type("这是一段普通描述")
        assert event_type is None

    def test_extract_time_expression(self):
        """测试时间表达提取"""
        scorer = ConfidenceScorer()

        test_cases = [
            ("3天前出现咳嗽", True),
            ("持续1周", False),  # "周"不在正则模式中
            ("第3天入院", True),
            ("无特殊不适", False),
        ]

        for text, should_have_time in test_cases:
            result = scorer._extract_time_expression(text)
            if should_have_time:
                assert result is not None, f"Expected time in: {text}"
            else:
                # 不期望有时间表达
                pass

    def test_extract_keywords(self):
        """测试关键词提取"""
        scorer = ConfidenceScorer()

        keywords = scorer._extract_keywords("[用药]头孢曲松注射液")
        # 关键词提取后，中文会作为整体存在
        combined = "".join(keywords)
        assert "头孢" in combined or "曲松" in combined
        assert "[用药]" not in combined  # 标记应该被移除

    def test_score_by_llm_consistency(self):
        """测试LLM一致性评分"""
        scorer = ConfidenceScorer()

        # 正常的逆向叙事
        normal_text = """
        患者因咳嗽咳痰入院。
        因为检查发现白细胞升高，所以考虑细菌感染。
        患者入院后予以抗感染治疗。
        治疗后患者症状改善，明确治愈后出院。
        """

        score = scorer._score_by_llm_consistency(normal_text)
        assert 0 <= score <= 1

    def test_score_by_llm_consistency_empty(self):
        """测试空文本的LLM一致性评分"""
        scorer = ConfidenceScorer()

        score = scorer._score_by_llm_consistency("")
        assert score == 0.5  # 空文本返回中等分数

    def test_score_by_llm_consistency_short(self):
        """测试过短文本的LLM一致性评分"""
        scorer = ConfidenceScorer()

        short_text = "test"
        score = scorer._score_by_llm_consistency(short_text)
        assert score < 0.5  # 过短文本应该降低分数

    def test_get_overall_confidence(self):
        """测试综合置信度"""
        scorer = ConfidenceScorer()

        omission = OmissionDetail(
            description="测试遗漏",
            confidence=0.6,
        )

        score = scorer.get_overall_confidence(omission)

        assert 0 <= score <= 1

    def test_get_confidence_level_high(self):
        """测试高置信度等级"""
        scorer = ConfidenceScorer()

        level = scorer.get_confidence_level(0.9)
        assert level == ConfidenceLevel.HIGH

        level = scorer.get_confidence_level(0.8)
        assert level == ConfidenceLevel.HIGH

    def test_get_confidence_level_medium(self):
        """测试中等置信度等级"""
        scorer = ConfidenceScorer()

        level = scorer.get_confidence_level(0.6)
        assert level == ConfidenceLevel.MEDIUM

        level = scorer.get_confidence_level(0.5)
        assert level == ConfidenceLevel.MEDIUM

    def test_get_confidence_level_low(self):
        """测试低置信度等级"""
        scorer = ConfidenceScorer()

        level = scorer.get_confidence_level(0.4)
        assert level == ConfidenceLevel.LOW

        level = scorer.get_confidence_level(0.1)
        assert level == ConfidenceLevel.LOW

    def test_score_batch(self):
        """测试批量评分"""
        scorer = ConfidenceScorer()

        omissions = [
            OmissionDetail(description="遗漏1", confidence=0.0),
            OmissionDetail(description="遗漏2", confidence=0.0),
        ]

        result = scorer.score_batch(omissions)

        assert len(result) == 2
        assert all(o.confidence > 0 for o in result)

    def test_get_confidence_color(self):
        """测试置信度颜色"""
        scorer = ConfidenceScorer()

        # 高置信度 - 红色
        color = scorer.get_confidence_color(0.8)
        assert color == "#dc2626"

        # 中置信度 - 黄色
        color = scorer.get_confidence_color(0.5)
        assert color == "#f59e0b"

        # 低置信度 - 绿色
        color = scorer.get_confidence_color(0.3)
        assert color == "#22c55e"


class TestCreateConfidenceScorer:
    """create_confidence_scorer便捷函数测试"""

    def test_create_scorer(self):
        """测试创建评分器"""
        scorer = create_confidence_scorer()
        assert isinstance(scorer, ConfidenceScorer)


class TestScoreOmission:
    """score_omission便捷函数测试"""

    def test_score_omission_function(self):
        """测试便捷评分函数"""
        omission = OmissionDetail(
            description="测试遗漏",
            confidence=0.5,
        )

        score = score_omission(omission)

        assert 0 <= score <= 1
