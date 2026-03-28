/**
 * API 调用模块
 * 与后端 FastAPI 服务通信
 */

const API_BASE = 'http://localhost:8000';

const api = {
    /**
     * 单条病历分析
     * @param {string} text - 病历文本
     * @param {object} options - 可选参数
     * @returns {Promise<object>} 分析结果
     */
    async analyze(text, options = {}) {
        const response = await fetch(`${API_BASE}/analyze`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                text: text,
                use_mock: options.use_mock !== false,
                model_name: options.model_name || 'gpt-4',
                temperature: options.temperature || 0.7,
            }),
        });

        if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            throw new Error(error.detail || `请求失败: ${response.status}`);
        }

        return response.json();
    },

    /**
     * 批量病历分析
     * @param {string[]} records - 病历文本数组
     * @param {object} options - 可选参数
     * @returns {Promise<object>} 批量分析结果
     */
    async analyzeBatch(records, options = {}) {
        const response = await fetch(`${API_BASE}/analyze/batch`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                records: records,
                use_mock: options.use_mock !== false,
                model_name: options.model_name || 'gpt-4',
                temperature: options.temperature || 0.7,
            }),
        });

        if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            throw new Error(error.detail || `请求失败: ${response.status}`);
        }

        return response.json();
    },

    /**
     * 获取分析报告
     * @param {string} reportId - 报告ID
     * @returns {Promise<object>} 报告详情
     */
    async getReport(reportId) {
        const response = await fetch(`${API_BASE}/report/${reportId}`);

        if (!response.ok) {
            const error = await response.json().catch(() => ({}));
            throw new Error(error.detail || `请求失败: ${response.status}`);
        }

        return response.json();
    },

    /**
     * 健康检查
     * @returns {Promise<object>} 健康状态
     */
    async healthCheck() {
        const response = await fetch(`${API_BASE}/health`);

        if (!response.ok) {
            throw new Error(`健康检查失败: ${response.status}`);
        }

        return response.json();
    },

    /**
     * 列出所有报告
     * @returns {Promise<object>} 报告列表
     */
    async listReports() {
        const response = await fetch(`${API_BASE}/reports`);

        if (!response.ok) {
            throw new Error(`获取报告列表失败: ${response.status}`);
        }

        return response.json();
    },

    /**
     * 清空所有报告
     * @returns {Promise<object>} 操作结果
     */
    async clearReports() {
        const response = await fetch(`${API_BASE}/reports`, {
            method: 'DELETE',
        });

        if (!response.ok) {
            throw new Error(`清空报告失败: ${response.status}`);
        }

        return response.json();
    },
};

// 导出为全局变量
window.api = api;
