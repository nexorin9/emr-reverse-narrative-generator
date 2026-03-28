/**
 * MedicalRecordInput 组件
 * 病历文本输入组件 - 增强版
 */

const MedicalRecordInput = {
    name: 'MedicalRecordInput',
    props: {
        loading: {
            type: Boolean,
            default: false,
        },
    },
    emits: ['analyze'],
    template: `
        <div class="medical-record-input">
            <div class="input-wrapper">
                <el-input
                    type="textarea"
                    v-model="recordText"
                    :rows="12"
                    placeholder="请粘贴出院病历文本...

示例格式：
患者：王XX，男，65岁
入院时间：2024-01-15
出院时间：2024-01-28
主诉：反复咳嗽咳痰10年，加重伴气促1周
入院诊断：1. 慢性阻塞性肺疾病 2. 肺部感染
出院诊断：1. 慢性阻塞性肺疾病急性加重 2. 肺部感染
住院经过：入院后完善相关检查，给予抗感染、平喘、化痰等对症治疗...
出院情况：患者咳嗽咳痰较前明显好转，无明显气促...
出院医嘱：1. 避免受凉 2. 继续用药 3. 定期复查"
                    @input="updateStats"
                    @focus="isFocused = true"
                    @blur="isFocused = false"
                    class="input-highlight"
                ></el-input>
            </div>

            <!-- 字符统计栏 -->
            <div class="input-stats-bar">
                <div class="stats-left">
                    <span class="char-count" :class="getCharCountClass">
                        {{ charCount }} 字符
                    </span>
                    <span class="separator">|</span>
                    <span class="word-count">{{ wordCount }} 字词</span>
                    <span v-if="lineCount > 0" class="separator">|</span>
                    <span v-if="lineCount > 0">{{ lineCount }} 行</span>
                </div>
                <div class="stats-right">
                    <span v-if="recordText.length > 0" class="clear-btn" @click="clearInput">
                        清空
                    </span>
                </div>
            </div>

            <!-- 输入提示 -->
            <div class="input-hints" v-if="showHints">
                <div class="hint-item" :class="{ 'hint-active': hasPatientInfo }">
                    <span class="hint-icon">👤</span>
                    <span>患者信息</span>
                </div>
                <div class="hint-item" :class="{ 'hint-active': hasDiagnosis }">
                    <span class="hint-icon">💊</span>
                    <span>诊断</span>
                </div>
                <div class="hint-item" :class="{ 'hint-active': hasTimeline }">
                    <span class="hint-icon">⏱️</span>
                    <span>时间线</span>
                </div>
                <div class="hint-item" :class="{ 'hint-active': hasTreatment }">
                    <span class="hint-icon">🏥</span>
                    <span>住院经过</span>
                </div>
            </div>

            <el-button
                type="primary"
                :loading="loading"
                :disabled="!canAnalyze"
                @click="handleAnalyze"
                class="btn-analyze"
                size="large"
            >
                <template #icon>
                    <span v-if="!loading">🔍</span>
                </template>
                {{ loading ? '分析中...' : '开始分析' }}
            </el-button>

            <!-- 最小长度提示 -->
            <div class="min-length-hint" v-if="recordText.length > 0 && recordText.length < 10">
                <span class="hint-warning">⚠️</span>
                请输入至少 10 个字符以进行分析
            </div>
        </div>
    `,
    data() {
        return {
            recordText: '',
            charCount: 0,
            wordCount: 0,
            lineCount: 0,
            isFocused: false,
        };
    },
    computed: {
        canAnalyze() {
            return this.recordText.trim().length >= 10;
        },
        showHints() {
            return this.isFocused && this.recordText.length > 0;
        },
        hasPatientInfo() {
            return /患者[：:]\s*[\u4e00-\u9fa5]{2,4}[，,]\s*[男女]/.test(this.recordText);
        },
        hasDiagnosis() {
            return /诊断/.test(this.recordText);
        },
        hasTimeline() {
            return /入院时间|出院时间|住院/.test(this.recordText);
        },
        hasTreatment() {
            return /住院经过|治疗|出院情况/.test(this.recordText);
        },
        getCharCountClass() {
            if (this.charCount < 10) return 'char-count-low';
            if (this.charCount < 100) return 'char-count-medium';
            return 'char-count-good';
        },
    },
    methods: {
        updateStats() {
            const text = this.recordText;
            this.charCount = text.length;

            // 中文字符按字数计，英文按单词计
            const chineseChars = (text.match(/[\u4e00-\u9fa5]/g) || []).length;
            const englishWords = (text.match(/[a-zA-Z]+/g) || []).length;
            this.wordCount = chineseChars + englishWords;

            // 统计行数
            const lines = text.split('\n').filter(line => line.trim().length > 0);
            this.lineCount = lines.length;
        },
        clearInput() {
            this.recordText = '';
            this.charCount = 0;
            this.wordCount = 0;
            this.lineCount = 0;
        },
        handleAnalyze() {
            if (!this.canAnalyze || this.loading) return;
            this.$emit('analyze', this.recordText);
        },
    },
};

window.MedicalRecordInput = MedicalRecordInput;
