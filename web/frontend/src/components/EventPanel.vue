<template>
  <div class="event-panel">
    <h3 class="panel-title">实时事件</h3>
    <div class="event-summary" v-if="congestionText || wrongWayCount > 0 || intrusionCount > 0">
      <div v-if="congestionText" class="alert alert-congestion">
        🚗 {{ congestionText }}
      </div>
      <div v-if="wrongWayCount > 0" class="alert alert-wrong-way">
        🔄 逆行: {{ wrongWayCount }} 辆
      </div>
      <div v-if="intrusionCount > 0" class="alert alert-intrusion">
        🚫 入侵: {{ intrusionCount }} 辆
      </div>
    </div>
    <div class="event-list">
      <div v-if="tracks.length === 0" class="no-events">暂无检测事件</div>
      <div
        v-for="track in tracksWithEvents"
        :key="track.track_id"
        class="event-item"
        :class="getEventClass(track)"
      >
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

function getEventClass(track) {
  if (track.events?.is_intruding) return 'event-intrusion'
  if (track.events?.is_wrong_way) return 'event-wrong'
  if (track.events?.is_parked) return 'event-parked'
  if (track.events?.is_slow) return 'event-slow'
  return ''
}
</script>

<style scoped>
.event-panel {
  background: #1a2a3a;
  border: 1px solid #2a3a4a;
  border-radius: 8px;
  padding: 12px;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #4fc3f7;
  margin-bottom: 10px;
  padding-bottom: 6px;
  border-bottom: 1px solid #2a3a4a;
}

.event-summary {
  margin-bottom: 8px;
}

.alert {
  padding: 6px 10px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 4px;
}
.alert-congestion { background: rgba(244, 67, 54, 0.15); color: #ef5350; }
.alert-wrong-way { background: rgba(156, 39, 176, 0.15); color: #ce93d8; }
.alert-intrusion { background: rgba(255, 152, 0, 0.15); color: #ffb74d; }

.event-list {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}

.no-events {
  text-align: center;
  color: #5a6a7a;
  font-size: 12px;
  padding: 20px;
}

.event-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 4px;
  margin-bottom: 3px;
  font-size: 12px;
  background: #0f1923;
}

.event-id {
  color: #4fc3f7;
  font-weight: 600;
  min-width: 30px;
}

.event-class {
  color: #b0bec5;
}

.event-tags {
  display: flex;
  gap: 4px;
  margin-left: auto;
}

.tag {
  padding: 1px 6px;
  border-radius: 3px;
  font-size: 11px;
  font-weight: 600;
}
.tag-parked { background: rgba(244, 67, 54, 0.2); color: #ef5350; }
.tag-slow { background: rgba(33, 150, 243, 0.2); color: #64b5f6; }
.tag-wrong { background: rgba(156, 39, 176, 0.2); color: #ce93d8; }
.tag-intrusion { background: rgba(255, 152, 0, 0.2); color: #ffb74d; }

.event-parked { border-left: 3px solid #ef5350; }
.event-slow { border-left: 3px solid #64b5f6; }
.event-wrong { border-left: 3px solid #ce93d8; }
.event-intrusion { border-left: 3px solid #ffb74d; }
</style>
