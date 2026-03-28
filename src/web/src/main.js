/**
 * Vue 应用入口
 * 病历逆向叙事生成器 Web 界面
 */

const { createApp, ref } = Vue;

const App = {
    name: 'App',
    components: {
        MedicalRecordInput: window.MedicalRecordInput,
        AnalysisResult: window.AnalysisResult,
        Toast: window.Toast,
    },
    template: `
        <div id="app">
            <div class="app-header">
                <h1><span class="text-highlight">病历逆向叙事生成器</span></h1>
                <p>从出院病历的结局倒推重写完整叙事，与原始正向病历对比，标记遗漏线索</p>
            </div>

            <div class="main-content">
                <div class="panel input-panel">
                    <div class="panel-title">病历输入</div>
                    <medical-record-input
                        ref="inputComponent"
                        @analyze="handleAnalyze"
                        :loading="loading">
                    </medical-record-input>
                </div>

                <div class="panel result-panel">
                    <div class="panel-title">分析结果</div>
                    <analysis-result
                        v-if="report"
                        :report="report">
                    </analysis-result>
                    <div v-else class="empty-state">
                        <div class="empty-state-icon">📋</div>
                        <div class="empty-state-text">请在左侧输入病历文本<br>点击「开始分析」获取结果</div>
                    </div>
                </div>
            </div>

            <!-- Toast 通知组件 -->
            <toast ref="toast"></toast>

            <!-- 加载遮罩 -->
            <div v-if="loading" class="loading-overlay">
                <div class="spinner"></div>
                <div class="loading-text">{{ loadingText }}</div>
            </div>
        </div>
    `,
    setup() {
        const loading = ref(false);
        const loadingText = ref('正在连接服务器...');
        const report = ref(null);
        const toast = ref(null);

        const showToast = (type, message, title) => {
            if (toast.value) {
                toast.value.addToast({ type, message, title });
            } else {
                // 降级到 ElementPlus 消息
                ElementPlus.ElMessage({ type, message });
            }
        };

        const handleAnalyze = async (text) => {
            loading.value = true;
            loadingText.value = '正在分析病历...';

            try {
                // 模拟连接服务器延迟
                loadingText.value = '正在连接服务器...';
                await new Promise(resolve => setTimeout(resolve, 500));

                loadingText.value = '正在解析病历...';
                await new Promise(resolve => setTimeout(resolve, 800));

                loadingText.value = '正在构建时间线...';
                await new Promise(resolve => setTimeout(resolve, 600));

                loadingText.value = '正在生成逆向叙事...';
                await new Promise(resolve => setTimeout(resolve, 1000));

                loadingText.value = '正在进行差异分析...';
                await new Promise(resolve => setTimeout(resolve, 700));

                // 调用API
                const result = await api.analyze(text);
                report.value = result.report;
                showToast('success', '分析完成！', '成功');
            } catch (error) {
                console.error('分析失败:', error);
                showToast('error', '分析失败: ' + error.message, '错误');

                // 使用模拟数据作为降级
                report.value = generateMockReport();
                showToast('warning', '使用模拟数据进行演示', '降级模式');
            } finally {
                loading.value = false;
                loadingText.value = '';
            }
        };

        // 生成模拟报告数据（用于演示）
        const generateMockReport = () => {
            return {
                record: {
                    patient_id: 'MOCK_' + Date.now(),
                    admission_time: new Date(Date.now() - 13 * 24 * 60 * 60 * 1000).toISOString(),
                    discharge_time: new Date().toISOString(),
                    diagnosis: '慢性阻塞性肺疾病急性加重',
                    secondary_diagnoses: ['肺部感染', '肺气肿'],
                    department: '呼吸内科',
                    discharge_outcome: '好转',
                    original_text: '（模拟数据）',
                },
                timeline: {
                    events: [
                        {
                            event_type: '入院',
                            timestamp: new Date(Date.now() - 13 * 24 * 60 * 60 * 1000).toISOString(),
                            description: '患者因"反复咳嗽咳痰10年，加重伴气促1周"入院',
                            source: 'HIS系统',
                        },
                        {
                            event_type: '诊断',
                            timestamp: new Date(Date.now() - 12 * 24 * 60 * 60 * 1000).toISOString(),
                            description: '明确诊断为慢性阻塞性肺疾病急性加重',
                            source: '电子病历',
                        },
                        {
                            event_type: '检验结果',
                            timestamp: new Date(Date.now() - 12 * 24 * 60 * 60 * 1000).toISOString(),
                            description: '血常规示白细胞升高，PCT升高提示细菌感染',
                            source: 'LIS系统',
                        },
                        {
                            event_type: '医嘱',
                            timestamp: new Date(Date.now() - 12 * 24 * 60 * 60 * 1000).toISOString(),
                            description: '开具抗感染、平喘、化痰药物',
                            source: 'HIS系统',
                        },
                        {
                            event_type: '用药',
                            timestamp: new Date(Date.now() - 11 * 24 * 60 * 60 * 1000).toISOString(),
                            description: '开始静脉滴注抗生素治疗',
                            source: '护理系统',
                        },
                        {
                            event_type: '病程记录',
                            timestamp: new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString(),
                            description: '患者症状有所好转，咳嗽咳痰减轻',
                            source: '电子病历',
                        },
                        {
                            event_type: '检验结果',
                            timestamp: new Date(Date.now() - 5 * 24 * 60 * 60 * 1000).toISOString(),
                            description: '复查血常规示白细胞降至正常',
                            source: 'LIS系统',
                        },
                        {
                            event_type: '出院',
                            timestamp: new Date().toISOString(),
                            description: '患者病情好转出院',
                            source: 'HIS系统',
                        },
                    ],
                    start_time: new Date(Date.now() - 13 * 24 * 60 * 60 * 1000).toISOString(),
                    end_time: new Date().toISOString(),
                    phases: {},
                },
                reverse_narrative: {
                    generated_text: '根据患者出院时的"好转"结局推断：患者对初始抗感染治疗反应良好，感染得到有效控制。病程中白细胞从升高降至正常，提示细菌感染已被清除。患者咳嗽咳痰症状的改善表明气道炎症得到缓解。可能存在的遗漏线索：在院期间未记录患者肺功能评估结果，未见支气管舒张试验结果，未记录戒烟建议（该患者有吸烟史）。',
                    basis: [
                        '出院结局为"好转"',
                        '感染指标（白细胞、PCT）从升高到恢复正常',
                        '症状从"咳嗽咳痰加重"到"症状好转"',
                    ],
                    evidence_items: [
                        '入院时白细胞: 12.5×10^9/L',
                        '出院时白细胞: 7.2×10^9/L',
                        '入院时PCT: 0.8ng/mL',
                        '出院时PCT: 0.1ng/mL',
                    ],
                    confidence: 0.85,
                    confidence_level: 'high',
                    model_used: 'mock-gpt-4',
                    generated_at: new Date().toISOString(),
                },
                diff_result: {
                    omissions: [
                        {
                            description: '未记录肺功能评估结果',
                            location: '病程记录-检查部分',
                            line_number: 5,
                            confidence: 0.78,
                            category: '检查遗漏',
                        },
                        {
                            description: '未记录戒烟建议',
                            location: '出院医嘱',
                            line_number: 8,
                            confidence: 0.72,
                            category: '健康教育遗漏',
                        },
                        {
                            description: '未记录支气管舒张试验结果',
                            location: '检查报告',
                            confidence: 0.65,
                            category: '检查遗漏',
                        },
                    ],
                    forward_narrative: '患者因"反复咳嗽咳痰10年，加重伴气促1周"入院。入院后完善检查，给予抗感染、平喘、化痰等对症治疗。住院期间患者症状好转，无明显咳嗽咳痰，无气促发作。复查相关指标好转后出院。',
                    reverse_narrative: '根据出院结局倒推：患者对治疗反应良好，感染得到控制。推断在院期间需关注氧合状态、气道通畅性，以及感染控制情况。',
                    overall_confidence: 0.82,
                },
                suggestions: [
                    '建议完善肺功能检查，明确气流受限程度',
                    'COPD患者应强烈建议戒烟',
                    '建议出院后继续吸入支气管舒张剂治疗',
                    '建议门诊随访复查肺功能',
                ],
                processing_time: 3.12,
                report_id: 'MOCK_' + Date.now(),
                created_at: new Date().toISOString(),
            };
        };

        return {
            loading,
            loadingText,
            report,
            handleAnalyze,
            toast,
        };
    },
};

// 创建并挂载 Vue 应用
const app = createApp(App);
app.use(ElementPlus);
app.mount('#app');

// 初始化 Toast 实例供全局使用
window.__toastInstance__ = app.config.globalProperties.$toast;
