<template>
  <div class="stats-panel">
    <h3 class="panel-title">性能指标</h3>
    <div class="stats-grid">
      <div class="stat-item">
        <span class="stat-label">FPS</span>
        <span class="stat-value" :class="{ warning: stats.fps < 10 }">{{ stats.fps || 0 }}</span>
      </div>
      <div class="stat-item">
        <span class="stat-label">延迟</span>
        <span class="stat-value">{{ stats.avg_latency_ms?.toFixed(0) || 0 }}ms</span>
      </div>
      <div class="stat-item">
        <span class="stat-label">CPU</span>
        <span class="stat-value" :class="{ warning: stats.cpu_percent > 80 }">{{ stats.cpu_percent?.toFixed(0) || 0 }}%</span>
      </div>
      <div class="stat-item">
        <span class="stat-label">内存</span>
        <span class="stat-value">{{ stats.mem_mb?.toFixed(0) || 0 }}MB</span>
      </div>
      <div class="stat-item">
        <span class="stat-label">车辆数</span>
        <span class="stat-value highlight">{{ stats.track_count || 0 }}</span>
      </div>
      <div class="stat-item">
        <span class="stat-label">帧数</span>
        <span class="stat-value">{{ stats.total_frames || 0 }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
const props = defineProps({
  stats: Object,
  frameData: Object,
})
</script>

<style scoped>
.stats-panel {
  background: #1a2a3a;
  border: 1px solid #2a3a4a;
  border-radius: 8px;
  padding: 12px;
}

.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #4fc3f7;
  margin-bottom: 10px;
  padding-bottom: 6px;
  border-bottom: 1px solid #2a3a4a;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 8px 4px;
  background: #0f1923;
  border-radius: 6px;
}

.stat-label {
  font-size: 11px;
  color: #7a8a9a;
  margin-bottom: 4px;
}

.stat-value {
  font-size: 18px;
  font-weight: 700;
  color: #e0e6ed;
  font-variant-numeric: tabular-nums;
}

.stat-value.warning {
  color: #ff9800;
}

.stat-value.highlight {
  color: #69f0ae;
}
</style>
