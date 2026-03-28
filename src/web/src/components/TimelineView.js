/**
 * TimelineView 组件
 * 时间线展示组件 - 增强版（支持横向滚动）
 */

const TimelineView = {
    name: 'TimelineView',
    props: {
        timeline: {
            type: Object,
            required: true,
        },
    },
    data() {
        return {
            viewMode: 'vertical', // 'vertical' or 'horizontal'
        };
    },
    template: `
        <div class="timeline-view">
            <!-- 视图切换 -->
            <div class="timeline-controls" v-if="events && events.length > 0">
                <div class="view-toggle">
                    <button
                        class="toggle-btn"
                        :class="{ active: viewMode === 'vertical' }"
                        @click="viewMode = 'vertical'"
                    >
                        📋 列表
                    </button>
                    <button
                        class="toggle-btn"
                        :class="{ active: viewMode === 'horizontal' }"
                        @click="viewMode = 'horizontal'"
                    >
                        ➡️ 时间轴
                    </button>
                </div>
                <div class="event-count">
                    共 {{ events.length }} 个事件
                </div>
            </div>

            <!-- 垂直列表视图 -->
            <div v-if="events && events.length > 0" class="timeline-container" v-show="viewMode === 'vertical'">
                <div
                    v-for="(event, index) in events"
                    :key="index"
                    class="timeline-item"
                >
                    <div class="timeline-marker">
                        <div
                            class="timeline-dot"
                            :class="getEventTypeClass(event.event_type)"
                        ></div>
                        <div v-if="index < events.length - 1" class="timeline-line"></div>
                    </div>
                    <div class="timeline-content">
                        <div class="timeline-header">
                            <span class="timeline-time">{{ formatTime(event.timestamp) }}</span>
                            <span class="timeline-phase" v-if="event.phase">
                                {{ event.phase }}
                            </span>
                        </div>
                        <div class="timeline-desc">
                            <strong>{{ event.event_type }}</strong>
                            <span v-if="event.description">：{{ event.description }}</span>
                        </div>
                        <div v-if="event.source" class="timeline-source">
                            来源：{{ event.source }}
                        </div>
                    </div>
                </div>
            </div>

            <!-- 横向滚动视图 -->
            <div v-if="events && events.length > 0" class="timeline-scroll-wrapper" v-show="viewMode === 'horizontal'">
                <div class="timeline-scroll-container" ref="scrollContainer">
                    <div class="timeline-horizontal">
                        <div
                            v-for="(event, index) in events"
                            :key="index"
                            class="timeline-horizontal-item"
                            :class="getEventTypeClass(event.event_type)"
                        >
                            <div class="h-time">{{ formatTimeShort(event.timestamp) }}</div>
                            <div class="h-type">{{ event.event_type }}</div>
                            <div class="h-desc" v-if="event.description">
                                {{ truncateText(event.description, 30) }}
                            </div>
                            <div class="h-source" v-if="event.source">
                                {{ event.source }}
                            </div>
                        </div>
                    </div>
                </div>
                <!-- 滚动提示 -->
                <div class="scroll-hint" v-if="events.length > 5">
                    <span>← 左右滑动查看更多 →</span>
                </div>
            </div>

            <!-- 空状态 -->
            <div v-else class="timeline-empty">
                <el-empty description="暂无时间线数据" :image-size="60"></el-empty>
            </div>
        </div>
    `,
    computed: {
        events() {
            return this.timeline?.events || [];
        },
    },
    methods: {
        formatTime(timestamp) {
            if (!timestamp) return '';
            try {
                const date = new Date(timestamp);
                if (isNaN(date.getTime())) return timestamp;
                return date.toLocaleString('zh-CN', {
                    year: 'numeric',
                    month: '2-digit',
                    day: '2-digit',
                    hour: '2-digit',
                    minute: '2-digit',
                });
            } catch {
                return timestamp;
            }
        },
        formatTimeShort(timestamp) {
            if (!timestamp) return '';
            try {
                const date = new Date(timestamp);
                if (isNaN(date.getTime())) return timestamp;
                return date.toLocaleString('zh-CN', {
                    month: '2-digit',
                    day: '2-digit',
                    hour: '2-digit',
                    minute: '2-digit',
                });
            } catch {
                return timestamp;
            }
        },
        truncateText(text, maxLength) {
            if (!text || text.length <= maxLength) return text;
            return text.substring(0, maxLength) + '...';
        },
        getEventTypeClass(eventType) {
            const typeMap = {
                '入院': 'event-high',
                '出院': 'event-high',
                '手术/操作': 'event-medium',
                '手术': 'event-medium',
                '检验结果': 'event-low',
                '诊断': 'event-medium',
                '护理记录': 'event-low',
                '生命体征': 'event-low',
                '医嘱': 'event-low',
            };
            return typeMap[eventType] || 'event-default';
        },
    },
};

window.TimelineView = TimelineView;
