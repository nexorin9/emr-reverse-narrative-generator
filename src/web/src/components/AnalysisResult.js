/**
 * AnalysisResult 组件
 * 完整分析结果展示组件 - 增强版（支持展开/折叠）
 */

const AnalysisResult = {
    name: 'AnalysisResult',
    props: {
        report: {
            type: Object,
            required: true,
        },
    },
    data() {
        return {
            expandedSections: {
                basicInfo: true,
                secondaryDiagnosis: true,
                timeline: true,
                reverseNarrative: true,
                diffResult: true,
                suggestions: true,
            },
        };
    },
    template: `
        <div class="analysis-result">
            <!-- 基本信息 - 可折叠 -->
            <div class="collapsible-card">
                <div
                    class="collapsible-card-header"
                    :class="{ active: expandedSections.basicInfo }"
                    @click="toggleSection('basicInfo')"
                >
                    <div class="collapsible-card-title">
                        <span>📋</span> 病历基本信息
                    </div>
                    <span class="collapsible-card-icon" :class="{ expanded: expandedSections.basicInfo }">
                        ▼
                    </span>
                </div>
                <div class="collapsible-card-body" :class="{ expanded: expandedSections.basicInfo }">
                    <el-descriptions :column="2" border size="small">
                        <el-descriptions-item label="患者ID">
                            {{ report.record?.patient_id || '未知' }}
                        </el-descriptions-item>
                        <el-descriptions-item label="科室">
                            {{ report.record?.department || '未知' }}
                        </el-descriptions-item>
                        <el-descriptions-item label="入院时间">
                            {{ formatDateTime(report.record?.admission_time) }}
                        </el-descriptions-item>
                        <el-descriptions-item label="出院时间">
                            {{ formatDateTime(report.record?.discharge_time) }}
                        </el-descriptions-item>
                        <el-descriptions-item label="主要诊断" :span="2">
                            {{ report.record?.diagnosis || '未知' }}
                        </el-descriptions-item>
                        <el-descriptions-item label="出院结局" :span="2">
                            {{ report.record?.discharge_outcome || '未知' }}
                        </el-descriptions-item>
                    </el-descriptions>
                </div>
            </div>

            <!-- 次要诊断 - 可折叠 -->
            <div v-if="report.record?.secondary_diagnoses?.length > 0" class="collapsible-card">
                <div
                    class="collapsible-card-header"
                    :class="{ active: expandedSections.secondaryDiagnosis }"
                    @click="toggleSection('secondaryDiagnosis')"
                >
                    <div class="collapsible-card-title">
                        <span>📝</span> 次要诊断
                        <el-tag size="small" type="info" style="margin-left: 8px;">
                            {{ report.record.secondary_diagnoses.length }} 项
                        </el-tag>
                    </div>
                    <span class="collapsible-card-icon" :class="{ expanded: expandedSections.secondaryDiagnosis }">
                        ▼
                    </span>
                </div>
                <div class="collapsible-card-body" :class="{ expanded: expandedSections.secondaryDiagnosis }">
                    <el-tag
                        v-for="(diag, index) in report.record.secondary_diagnoses"
                        :key="index"
                        style="margin-right: 8px; margin-bottom: 8px;"
                    >
                        {{ diag }}
                    </el-tag>
                </div>
            </div>

            <!-- 时间线 - 可折叠 -->
            <div class="collapsible-card">
                <div
                    class="collapsible-card-header"
                    :class="{ active: expandedSections.timeline }"
                    @click="toggleSection('timeline')"
                >
                    <div class="collapsible-card-title">
                        <span>⏱️</span> 临床事件时间线
                        <el-tag v-if="report.timeline?.events?.length" size="small" type="info" style="margin-left: 8px;">
                            {{ report.timeline.events.length }} 事件
                        </el-tag>
                    </div>
                    <span class="collapsible-card-icon" :class="{ expanded: expandedSections.timeline }">
                        ▼
                    </span>
                </div>
                <div class="collapsible-card-body" :class="{ expanded: expandedSections.timeline }">
                    <timeline-view :timeline="report.timeline || {}"></timeline-view>
                </div>
            </div>

            <!-- 逆向叙事 - 可折叠 -->
            <div class="collapsible-card">
                <div
                    class="collapsible-card-header"
                    :class="{ active: expandedSections.reverseNarrative }"
                    @click="toggleSection('reverseNarrative')"
                >
                    <div class="collapsible-card-title">
                        <span>🔄</span> 逆向叙事分析
                        <span
                            v-if="report.reverse_narrative?.confidence"
                            class="confidence-badge"
                            :class="getConfidenceLevel(report.reverse_narrative.confidence)"
                            style="margin-left: 8px;"
                        >
                            {{ Math.round(report.reverse_narrative.confidence * 100) }}%
                        </span>
                    </div>
                    <span class="collapsible-card-icon" :class="{ expanded: expandedSections.reverseNarrative }">
                        ▼
                    </span>
                </div>
                <div class="collapsible-card-body" :class="{ expanded: expandedSections.reverseNarrative }">
                    <reverse-narrative-view
                        :reverse-narrative="report.reverse_narrative || {}"
                    ></reverse-narrative-view>
                </div>
            </div>

            <!-- 差异结果 - 可折叠 -->
            <div class="collapsible-card">
                <div
                    class="collapsible-card-header"
                    :class="{ active: expandedSections.diffResult }"
                    @click="toggleSection('diffResult')"
                >
                    <div class="collapsible-card-title">
                        <span>⚠️</span> 遗漏线索分析
                        <el-tag
                            v-if="report.diff_result?.omissions?.length"
                            size="small"
                            type="danger"
                            style="margin-left: 8px;"
                        >
                            {{ report.diff_result.omissions.length }} 项
                        </el-tag>
                    </div>
                    <span class="collapsible-card-icon" :class="{ expanded: expandedSections.diffResult }">
                        ▼
                    </span>
                </div>
                <div class="collapsible-card-body" :class="{ expanded: expandedSections.diffResult }">
                    <diff-result-view
                        :diff-result="report.diff_result || {}"
                    ></diff-result-view>
                </div>
            </div>

            <!-- 综合建议 - 可折叠 -->
            <div v-if="report.suggestions && report.suggestions.length > 0" class="collapsible-card">
                <div
                    class="collapsible-card-header"
                    :class="{ active: expandedSections.suggestions }"
                    @click="toggleSection('suggestions')"
                >
                    <div class="collapsible-card-title">
                        <span>💡</span> 综合建议
                        <el-tag size="small" type="success" style="margin-left: 8px;">
                            {{ report.suggestions.length }} 条
                        </el-tag>
                    </div>
                    <span class="collapsible-card-icon" :class="{ expanded: expandedSections.suggestions }">
                        ▼
                    </span>
                </div>
                <div class="collapsible-card-body" :class="{ expanded: expandedSections.suggestions }">
                    <div class="suggestions-list">
                        <div
                            v-for="(suggestion, index) in report.suggestions"
                            :key="index"
                            class="suggestion-item"
                        >
                            <span class="suggestion-icon">•</span>
                            <span>{{ suggestion }}</span>
                        </div>
                    </div>
                </div>
            </div>

            <!-- 处理信息 -->
            <div class="result-footer">
                <div class="footer-item">
                    <span class="footer-label">报告ID:</span>
                    <span class="footer-value">{{ report.report_id || 'N/A' }}</span>
                </div>
                <div class="footer-item">
                    <span class="footer-label">处理耗时:</span>
                    <span class="footer-value">{{ report.processing_time?.toFixed(2) || '0' }} 秒</span>
                </div>
                <div class="footer-item">
                    <span class="footer-label">生成时间:</span>
                    <span class="footer-value">{{ formatDateTime(report.created_at) }}</span>
                </div>
            </div>
        </div>
    `,
    components: {
        TimelineView: window.TimelineView,
        ReverseNarrativeView: window.ReverseNarrativeView,
        DiffResultView: window.DiffResultView,
    },
    methods: {
        toggleSection(section) {
            this.expandedSections[section] = !this.expandedSections[section];
        },
        formatDateTime(value) {
            if (!value) return '未知';
            try {
                const date = new Date(value);
                if (isNaN(date.getTime())) return value;
                return date.toLocaleString('zh-CN', {
                    year: 'numeric',
                    month: '2-digit',
                    day: '2-digit',
                    hour: '2-digit',
                    minute: '2-digit',
                });
            } catch {
                return value;
            }
        },
        getConfidenceLevel(confidence) {
            if (confidence >= 0.7) return 'confidence-high';
            if (confidence >= 0.4) return 'confidence-medium';
            return 'confidence-low';
        },
    },
};

window.AnalysisResult = AnalysisResult;
