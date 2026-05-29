<template>
  <div class="event-panel">
    <div class="panel-header">
      <span class="panel-title">实时事件</span>
      <span v-if="activeEvents > 0" class="event-count">{{ activeEvents }}</span>
    </div>
    <div class="event-summary" v-if="congestionText || wrongWayCount > 0 || intrusionCount > 0">
      <div v-if="congestionText" class="alert alert-congestion">
        <span class="alert-dot"></span>
        <span class="alert-text">{{ congestionText }}</span>
      </div>
      <div v-if="wrongWayCount > 0" class="alert alert-wrong-way">
        <span class="alert-dot"></span>
        <span class="alert-text">逆行: {{ wrongWayCount }} 辆</span>
      </div>
      <div v-if="intrusionCount > 0" class="alert alert-intrusion">
        <span class="alert-dot"></span>
        <span class="alert-text">入侵: {{ intrusionCount }} 辆</span>
      </div>
    </div>
    <div class="event-list">
      <div v-if="tracks.length === 0" class="no-events">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="empty-icon">
          <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>
        </svg>
        <span>暂无检测事件</span>
      </div>
      <div
        v-for="track in tracksWithEvents"
        :key="track.track_id"
        class="event-item"
        :class="getEventClass(track)"
      >
        <span class="event-marker" :class="getMarkerClass(track)"></span>
        <span class="event-id">#{{ track.track_id }}</span>
        <span class="event-class">{{ track.class_name }}</span>
        <span class="event-tags">
          <span v-if="track.events.is_parked" class="tag tag-parked">停车</span>
          <span v-if="track.events.is_slow" class="tag tag-slow">低速</span>
          <span v-if="track.events.is_wrong_way" class="tag tag-wrong">逆行</span>
          <span v-if="track.events.is_intruding" class="tag tag-intrusion">入侵</span>
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  events: Object,
})

const tracks = computed(() => props.events?.tracks || [])
const congestionText = computed(() => props.events?.congestion?.status_text || '')
const wrongWayCount = computed(() => props.events?.wrong_way_count || 0)
const intrusionCount = computed(() => props.events?.intrusion_count || 0)

const tracksWithEvents = computed(() =>
  tracks.value.filter(t => Object.values(t.events || {}).some(Boolean))
)

const activeEvents = computed(() => tracksWithEvents.value.length)

function getEventClass(track) {
  if (track.events?.is_intruding) return 'event-intrusion'
  if (track.events?.is_wrong_way) return 'event-wrong'
  if (track.events?.is_parked) return 'event-parked'
  if (track.events?.is_slow) return 'event-slow'
  return ''
}

function getMarkerClass(track) {
  if (track.events?.is_intruding) return 'marker-intrusion'
  if (track.events?.is_wrong_way) return 'marker-wrong'
  if (track.events?.is_parked) return 'marker-parked'
  if (track.events?.is_slow) return 'marker-slow'
  return ''
}
</script>

<style scoped>
.event-panel {
  background: rgba(255, 255, 255, 0.025);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 14px;
  padding: 16px;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.panel-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
}

.panel-title {
  font-size: 11px;
  font-weight: 600;
  color: #94a3b8;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

.event-count {
  background: rgba(239, 68, 68, 0.15);
  color: #fca5a5;
  font-size: 10px;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 8px;
}

.event-summary {
  margin-bottom: 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.alert {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 500;
}
.alert-congestion { background: rgba(239, 68, 68, 0.08); }
.alert-wrong-way { background: rgba(168, 85, 247, 0.08); }
.alert-intrusion { background: rgba(251, 146, 60, 0.08); }

.alert-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
  box-shadow: 0 0 6px currentColor;
}
.alert-congestion .alert-dot { background: #f87171; color: #f87171; }
.alert-wrong-way .alert-dot { background: #c084fc; color: #c084fc; }
.alert-intrusion .alert-dot { background: #fdba74; color: #fdba74; }

.alert-congestion .alert-text { color: #fca5a5; }
.alert-wrong-way .alert-text { color: #d8b4fe; }
.alert-intrusion .alert-text { color: #fed7aa; }

.event-list {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}

.no-events {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  text-align: center;
  color: #475569;
  font-size: 12px;
  padding: 28px;
}
.empty-icon {
  opacity: 0.3;
}

.event-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 8px;
  margin-bottom: 2px;
  font-size: 12px;
  background: rgba(255,255,255,0.015);
  border: 1px solid transparent;
  transition: all 0.15s;
}
.event-item:hover {
  background: rgba(255,255,255,0.035);
  border-color: rgba(255,255,255,0.05);
}

.event-marker {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
  box-shadow: 0 0 4px currentColor;
}
.marker-parked { background: #f87171; color: #f87171; }
.marker-slow { background: #60a5fa; color: #60a5fa; }
.marker-wrong { background: #c084fc; color: #c084fc; }
.marker-intrusion { background: #fdba74; color: #fdba74; }

.event-id {
  color: #94a3b8;
  font-weight: 500;
  min-width: 28px;
  font-variant-numeric: tabular-nums;
}

.event-class {
  color: #64748b;
}

.event-tags {
  display: flex;
  gap: 4px;
  margin-left: auto;
}

.tag {
  padding: 1px 7px;
  border-radius: 4px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.tag-parked { background: rgba(239, 68, 68, 0.12); color: #fca5a5; }
.tag-slow { background: rgba(96, 165, 250, 0.12); color: #93c5fd; }
.tag-wrong { background: rgba(168, 85, 247, 0.12); color: #d8b4fe; }
.tag-intrusion { background: rgba(251, 146, 60, 0.12); color: #fed7aa; }

.event-parked { border-left: 2px solid rgba(239, 68, 68, 0.4); }
.event-slow { border-left: 2px solid rgba(96, 165, 250, 0.4); }
.event-wrong { border-left: 2px solid rgba(168, 85, 247, 0.4); }
.event-intrusion { border-left: 2px solid rgba(251, 146, 60, 0.4); }
</style>
