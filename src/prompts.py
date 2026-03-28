"""
Prompt模板系统
集中管理所有LLM Prompt模板，支持自定义和调试
"""

import re
from typing import Any, Optional


# ==================== 逆向叙事Prompt模板 ====================

REVERSE_NARRATIVE_TEMPLATE = """你是一位资深临床医生，擅长从结果倒推诊疗过程。请根据以下出院结局和诊断，从时间线中提取关键线索，重写一个符合医学逻辑的逆向叙事。

## 诊断
{diagnosis}

## 出院结局
{outcome}

## 临床事件时间线
{timeline_text}

## 任务要求
1. 从结局倒推，识别导致该结局的关键诊疗节点
2. 识别时间线中可能被遗漏的线索或异常信号
3. 识别临床决策的关键分叉点
4. 用叙述性文字重写整个诊疗过程，突出关键发现和决策

## 输出格式（JSON）
{{
    "narrative": "逆向叙事文本（300-800字）",
    "basis": ["依据1", "依据2", ...],
    "evidence_items": ["关键证据1", "关键证据2", ...],
    "confidence": 0.0-1.0之间的置信度评分,
    "omission_hypotheses": ["可能的遗漏线索1", ...]
}}

请直接输出JSON，不要有其他内容。
"""

# ==================== 差异分析Prompt模板 ====================

DIFF_ANALYSIS_TEMPLATE = """你是一位资深临床病历质控专家。请对比分析以下原始病历（正向叙事）与逆向生成的叙事，找出两者之间的差异。

## 原始病历（正向叙事）
{forward_narrative}

## 逆向生成的叙事
{reverse_narrative}

## 时间线上下文
{timeline_context}

## 任务要求
1. 识别逆向叙事中提到的关键线索或发现，但原始病历中未明确记录的内容
2. 评估每项差异的临床重要性
3. 判断遗漏线索的可能性（高/中/低）

## 差异分类
- **用药差异**：药物种类、剂量、途径、频次等
- **检验差异**：未做的检查、异常结果未记录等
- **症状差异**：未记录的症状、体征变化等
- **诊断差异**：未考虑的鉴别诊断、未排除的疾病等
- **时间线差异**：事件顺序、时间间隔等

## 输出格式（JSON）
{{
    "omissions": [
        {{
            "description": "差异描述",
            "category": "差异类别（用药/检验/症状/诊断/时间线）",
            "confidence": 0.0-1.0置信度,
            "severity": "高/中/低",
            "possible_reason": "可能的解释"
        }}
    ],
    "overall_confidence": 0.0-1.0,
    "summary": "整体分析摘要"
}}

请直接输出JSON，不要有其他内容。
"""

# ==================== 主张提取Prompt模板 ====================

CLAIM_EXTRACTION_TEMPLATE = """你是一位资深临床病历分析专家。请从以下病历文本中提取所有关键临床主张。

## 病历文本
{medical_record_text}

## 任务要求
1. 提取所有诊断相关主张
2. 提取所有用药相关主张（药物名称、剂量、途径）
3. 提取所有检验相关主张（检验项目、结果）
4. 提取所有症状和体征描述
5. 提取所有手术和操作记录
6. 提取时间相关信息（入院、出院、住院天数、病程节点）

## 输出格式（JSON）
{{
    "diagnoses": ["诊断1", "诊断2", ...],
    "medications": ["用药1", "用药2", ...],
    "lab_results": ["检验1", "检验2", ...],
    "symptoms": ["症状1", "症状2", ...],
    "procedures": ["操作1", "操作2", ...],
    "timeline_events": ["事件1", "事件2", ...]
}}

请直接输出JSON，不要有其他内容。
"""

# ==================== 模板验证和渲染函数 ====================


class PromptValidationError(Exception):
    """Prompt模板验证错误"""
    pass


def validate_prompt_template(template: str, **kwargs) -> bool:
    """
    验证Prompt模板是否包含所有必需的占位符

    Args:
        template: Prompt模板字符串
        **kwargs: 模板渲染时使用的参数

    Returns:
        True if valid

    Raises:
        PromptValidationError: 当模板验证失败时
    """
    if not template:
        raise PromptValidationError("模板不能为空")

    # 提取模板中的所有占位符 {placeholder}
    placeholders = set(re.findall(r'\{([a-zA-Z_][a-zA-Z0-9_]*)\}', template))

    # 提取kwargs中的所有键
    provided_keys = set(kwargs.keys())

    # 检查是否有缺失的占位符
    missing = placeholders - provided_keys
    if missing:
        raise PromptValidationError(
            f"模板验证失败：缺少必需的参数 {missing}。"
            f"模板需要 {placeholders}，但只提供了 {provided_keys}"
        )

    return True


def render_prompt(template: str, **kwargs) -> str:
    """
    渲染Prompt模板

    Args:
        template: Prompt模板字符串
        **kwargs: 模板渲染时使用的参数

    Returns:
        渲染后的Prompt字符串

    Raises:
        PromptValidationError: 当模板验证失败时
    """
    # 先验证模板
    validate_prompt_template(template, **kwargs)

    # 渲染模板
    try:
        return template.format(**kwargs)
    except KeyError as e:
        raise PromptValidationError(f"模板渲染失败：缺少参数 {e}")
    except Exception as e:
        raise PromptValidationError(f"模板渲染失败：{e}")


def get_template_variables(template: str) -> list[str]:
    """
    提取模板中的所有占位符变量名

    Args:
        template: Prompt模板字符串

    Returns:
        占位符变量名列表
    """
    return re.findall(r'\{([a-zA-Z_][a-zA-Z0-9_]*)\}', template)


def has_template_variable(template: str, variable: str) -> bool:
    """
    检查模板是否包含指定的占位符变量

    Args:
        template: Prompt模板字符串
        variable: 变量名

    Returns:
        True if the variable exists in the template
    """
    return variable in get_template_variables(template)


# ==================== 便捷函数 ====================


def render_reverse_narrative_prompt(
    diagnosis: str,
    outcome: str,
    timeline_text: str,
    custom_template: Optional[str] = None
) -> str:
    """
    渲染逆向叙事Prompt的便捷函数

    Args:
        diagnosis: 诊断
        outcome: 出院结局
        timeline_text: 时间线文本
        custom_template: 可选的定制模板

    Returns:
        渲染后的Prompt
    """
    template = custom_template or REVERSE_NARRATIVE_TEMPLATE
    return render_prompt(
        template,
        diagnosis=diagnosis,
        outcome=outcome,
        timeline_text=timeline_text
    )


def render_diff_analysis_prompt(
    forward_narrative: str,
    reverse_narrative: str,
    timeline_context: str = "",
    custom_template: Optional[str] = None
) -> str:
    """
    渲染差异分析Prompt的便捷函数

    Args:
        forward_narrative: 正向叙事（原始病历）
        reverse_narrative: 逆向叙事
        timeline_context: 时间线上下文（可选）
        custom_template: 可选的定制模板

    Returns:
        渲染后的Prompt
    """
    template = custom_template or DIFF_ANALYSIS_TEMPLATE
    return render_prompt(
        template,
        forward_narrative=forward_narrative,
        reverse_narrative=reverse_narrative,
        timeline_context=timeline_context or "（无详细时间线）"
    )


def render_claim_extraction_prompt(
    medical_record_text: str,
    custom_template: Optional[str] = None
) -> str:
    """
    渲染主张提取Prompt的便捷函数

    Args:
        medical_record_text: 病历文本
        custom_template: 可选的定制模板

    Returns:
        渲染后的Prompt
    """
    template = custom_template or CLAIM_EXTRACTION_TEMPLATE
    return render_prompt(
        template,
        medical_record_text=medical_record_text
    )


# ==================== 模板系统配置 ====================


class PromptTemplateRegistry:
    """Prompt模板注册表，支持动态注册和切换模板"""

    def __init__(self):
        self._templates = {
            "reverse_narrative": REVERSE_NARRATIVE_TEMPLATE,
            "diff_analysis": DIFF_ANALYSIS_TEMPLATE,
            "claim_extraction": CLAIM_EXTRACTION_TEMPLATE,
        }

    def register(self, name: str, template: str) -> None:
        """
        注册新模板或覆盖现有模板

        Args:
            name: 模板名称
            template: 模板内容
        """
        self._templates[name] = template

    def get(self, name: str) -> str:
        """
        获取模板

        Args:
            name: 模板名称

        Returns:
            模板内容

        Raises:
            KeyError: 当模板不存在时
        """
        if name not in self._templates:
            raise KeyError(f"模板 '{name}' 不存在。可用的模板：{list(self._templates.keys())}")
        return self._templates[name]

    def list_templates(self) -> list[str]:
        """列出所有注册的模板名称"""
        return list(self._templates.keys())

    def render(self, template_name: str, **kwargs) -> str:
        """
        渲染指定名称的模板

        Args:
            template_name: 模板名称
            **kwargs: 渲染参数

        Returns:
            渲染后的Prompt
        """
        template = self.get(template_name)
        return render_prompt(template, **kwargs)


# 全局模板注册表实例
_default_registry = PromptTemplateRegistry()


def get_registry() -> PromptTemplateRegistry:
    """获取全局模板注册表实例"""
    return _default_registry


# 导出所有公共接口
__all__ = [
    # 模板常量
    "REVERSE_NARRATIVE_TEMPLATE",
    "DIFF_ANALYSIS_TEMPLATE",
    "CLAIM_EXTRACTION_TEMPLATE",
    # 验证和渲染函数
    "validate_prompt_template",
    "render_prompt",
    "get_template_variables",
    "has_template_variable",
    "PromptValidationError",
    # 便捷函数
    "render_reverse_narrative_prompt",
    "render_diff_analysis_prompt",
    "render_claim_extraction_prompt",
    # 模板注册表
    "PromptTemplateRegistry",
    "get_registry",
]