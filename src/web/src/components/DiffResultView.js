/**
 * DiffResultView 组件
 * 差异结果展示组件
 */

const DiffResultView = {
    name: 'DiffResultView',
    props: {
        diffResult: {
            type: Object,
            required: true,
        },
    },
    template: `
        <div class="diff-result-view">
            <div v-if="omissions && omissions.length > 0" class="omissions-section">
                <div class="section-label">
                    识别到的遗漏线索
                    <span class="omission-count">{{ omissions.length }} 项</span>
                </div>
                <div
                    v-for="(omission, index) in omissions"
                    :key="index"
                    class="omission-item"
                    :style="{ borderLeftColor: getConfidenceColor(omission.confidence) }"
                >
                    <div class="omission-title">
                        {{ omission.description }}
                        <span
                            class="confidence-badge"
                            :class="getConfidenceLevel(omission.confidence)"
                            style="margin-left: 8px;"
                        >
                            {{ Math.round(omission.confidence * 100) }}%
                        </span>
                    </div>
                    <div class="omission-detail">
                        <div v-if="omission.category">
                            <strong>类别：</strong>{{ omission.category }}
                        </div>
                        <div v-if="omission.location">
                            <strong>位置：</strong>{{ omission.location }}
                        </div>
                        <div v-if="omission.line_number">
                            <strong>行号：</strong>{{ omission.line_number }}
                        </div>
                    </div>
                </div>
            </div>
            <div v-else class="omissions-empty">
                <el-empty description="未发现明显遗漏线索" :image-size="60"></el-empty>
            </div>

            <div v-if="diffResult.forward_narrative || diffResult.reverse_narrative" class="comparison-section" style="margin-top: 24px;">
                <div class="section-label">叙事对比</div>
                <el-tabs type="border-card">
                    <el-tab-pane label="原始叙事（正向）">
                        <div class="narrative-text" style="background: #f0f9ff;">
                            {{ diffResult.forward_narrative || '暂无原始叙事' }}
                        </div>
                    </el-tab-pane>
                    <el-tab-pane label="逆向叙事">
                        <div class="narrative-text" style="background: #fef2f2;">
                            {{ diffResult.reverse_narrative || '暂无逆向叙事' }}
                        </div>
                    </el-tab-pane>
                </el-tabs>
            </div>

            <div v-if="diffResult.overall_confidence" class="overall-confidence" style="margin-top: 16px;">
                <strong>整体置信度：</strong>
                <span
                    class="confidence-badge"
                    :class="getConfidenceLevel(diffResult.overall_confidence)"
                >
                    {{ Math.round(diffResult.overall_confidence * 100) }}%
                </span>
            </div>
        </div>
    `,
    computed: {
        omissions() {
            return this.diffResult?.omissions || [];
        },
    },
    methods: {
        getConfidenceLevel(confidence) {
            if (confidence >= 0.7) return 'high';
            if (confidence >= 0.4) return 'medium';
            return 'low';
        },
        getConfidenceColor(confidence) {
            if (confidence >= 0.7) return '#ef4444';
            if (confidence >= 0.4) return '#f59e0b';
            return '#22c55e';
        },
    },
};

window.DiffResultView = DiffResultView;
