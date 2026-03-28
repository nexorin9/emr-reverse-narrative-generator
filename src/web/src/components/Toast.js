/**
 * Toast 组件
 * 错误提示 Toast 通知组件
 */

const Toast = {
    name: 'Toast',
    template: `
        <teleport to="body">
            <div class="toast-container" v-if="toasts.length > 0">
                <div
                    v-for="toast in toasts"
                    :key="toast.id"
                    class="toast"
                    :class="'toast-' + toast.type"
                >
                    <span class="toast-icon">{{ getIcon(toast.type) }}</span>
                    <div class="toast-content">
                        <div v-if="toast.title" class="toast-title">{{ toast.title }}</div>
                        <div class="toast-message">{{ toast.message }}</div>
                    </div>
                    <button class="toast-close" @click="removeToast(toast.id)">&times;</button>
                </div>
            </div>
        </teleport>
    `,
    data() {
        return {
            toasts: [],
            nextId: 1,
        };
    },
    methods: {
        getIcon(type) {
            const icons = {
                success: '✓',
                error: '✕',
                warning: '⚠',
                info: 'ℹ',
            };
            return icons[type] || icons.info;
        },
        addToast(options) {
            const toast = {
                id: this.nextId++,
                type: options.type || 'info',
                title: options.title || '',
                message: options.message || '',
                duration: options.duration || 4000,
            };
            this.toasts.push(toast);

            if (toast.duration > 0) {
                setTimeout(() => {
                    this.removeToast(toast.id);
                }, toast.duration);
            }

            return toast.id;
        },
        removeToast(id) {
            const index = this.toasts.findIndex(t => t.id === id);
            if (index !== -1) {
                this.toasts.splice(index, 1);
            }
        },
        success(message, title = '成功') {
            return this.addToast({ type: 'success', message, title });
        },
        error(message, title = '错误') {
            return this.addToast({ type: 'error', message, title, duration: 6000 });
        },
        warning(message, title = '警告') {
            return this.addToast({ type: 'warning', message, title });
        },
        info(message, title = '提示') {
            return this.addToast({ type: 'info', message, title });
        },
    },
};

// 创建全局 Toast 实例方法
const createToastPlugin = {
    install(app) {
        const toastInstance = window.__toastInstance__;
        if (toastInstance) {
            app.config.globalProperties.$toast = {
                success: (msg, title) => toastInstance.success(msg, title),
                error: (msg, title) => toastInstance.error(msg, title),
                warning: (msg, title) => toastInstance.warning(msg, title),
                info: (msg, title) => toastInstance.info(msg, title),
            };
        }
    },
};

window.Toast = Toast;
window.createToastPlugin = createToastPlugin;
window.__toastInstance__ = null;
