/**
 * ReverseNarrativeView 组件
 * 逆向叙事展示组件
 */

const ReverseNarrativeView = {
    name: 'ReverseNarrativeView',
    props: {
        reverseNarrative: {
            type: Object,
            required: true,
        },
    },
    template: `
        <div class="reverse-narrative-view">
            <div v-if="reverseNarrative" class="narrative-content">
                <div class="narrative-header">
                    <span class="section-label">
                        逆向叙事文本
                        <span
                            class="confidence-badge"
                            :class="confidenceLevel"
                        >
                            {{ confidenceText }}
                        </span>
                    </span>
                </div>
                <div class="narrative-text">
                    {{ reverseNarrative.generated_text || '暂无逆向叙事' }}
                </div>

                <div v-if="reverseNarrative.basis && reverseNarrative.basis.length > 0" class="basis-section">
                    <div class="section-label">推断依据</div>
                    <ul class="basis-list">
                        <li v-for="(item, index) in reverseNarrative.basis" :key="index">
                            {{ item }}
                        </li>
                    </ul>
                </div>

                <div v-if="reverseNarrative.evidence_items && reverseNarrative.evidence_items.length > 0" class="evidence-section">
                    <div class="section-label">支撑证据</div>
                    <ul class="evidence-list">
                        <li v-for="(item, index) in reverseNarrative.evidence_items" :key="index">
                            {{ item }}
                        </li>
                    </ul>
                </div>

                <div v-if="reverseNarrative.model_used" class="model-info">
                    <small>生成模型：{{ reverseNarrative.model_used }}</small>
                </div>
            </div>
            <div v-else class="narrative-empty">
                <el-empty description="暂无逆向叙事数据" :image-size="60"></el-empty>
            </div>
        </div>
    `,
    computed: {
        confidenceLevel() {
            const level = this.reverseNarrative?.confidence_level;
            return level || 'medium';
        },
        confidenceText() {
            const level = this.confidenceLevel;
            const map = {
                'high': '高置信度',
                'medium': '中置信度',
                'low': '低置信度',
            };
            return map[level] || '中置信度';
        },
    },
};

window.ReverseNarrativeView = ReverseNarrativeView;
