<template>
  <div class="stats-panel">
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-icon stat-icon-fps">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>
          </svg>
        </div>
        <div class="stat-body">
          <span class="stat-label">FPS</span>
          <span class="stat-value" :class="{ warning: stats.fps < 10 }">{{ stats.fps || 0 }}</span>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon stat-icon-latency">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>
          </svg>
        </div>
        <div class="stat-body">
          <span class="stat-label">延迟</span>
          <span class="stat-value">{{ stats.avg_latency_ms?.toFixed(0) || 0 }}<span class="stat-unit">ms</span></span>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon stat-icon-cpu">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/>
          </svg>
        </div>
        <div class="stat-body">
          <span class="stat-label">CPU</span>
          <span class="stat-value" :class="{ warning: stats.cpu_percent > 80 }">{{ stats.cpu_percent?.toFixed(0) || 0 }}<span class="stat-unit">%</span></span>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon stat-icon-mem">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="2" y="6" width="20" height="12" rx="2"/><line x1="6" y1="10" x2="6" y2="14"/><line x1="10" y1="10" x2="10" y2="14"/><line x1="14" y1="10" x2="14" y2="14"/>
          </svg>
        </div>
        <div class="stat-body">
          <span class="stat-label">内存</span>
          <span class="stat-value">{{ stats.mem_mb?.toFixed(0) || 0 }}<span class="stat-unit">MB</span></span>
        </div>
      </div>
      <div class="stat-card stat-card-highlight">
        <div class="stat-icon stat-icon-track">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>
          </svg>
        </div>
        <div class="stat-body">
          <span class="stat-label">车辆数</span>
          <span class="stat-value highlight">{{ stats.track_count || 0 }}</span>
        </div>
      </div>
      <div class="stat-card">
        <div class="stat-icon stat-icon-frame">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/>
          </svg>
        </div>
        <div class="stat-body">
          <span class="stat-label">帧数</span>
          <span class="stat-value">{{ stats.total_frames || 0 }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  stats: Object,
  frameData: Object,
})
</script>

<style scoped>
.stats-panel {
  flex-shrink: 0;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 12px;
  background: rgba(255, 255, 255, 0.025);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 14px;
  transition: all 0.2s ease;
}
.stat-card:hover {
  background: rgba(255, 255, 255, 0.04);
  border-color: rgba(255, 255, 255, 0.1);
  transform: translateY(-1px);
}

.stat-card-highlight {
  background: rgba(16, 185, 129, 0.06);
  border-color: rgba(16, 185, 129, 0.12);
}
.stat-card-highlight:hover {
  background: rgba(16, 185, 129, 0.1);
  border-color: rgba(16, 185, 129, 0.2);
}

.stat-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  flex-shrink: 0;
}
.stat-icon-fps { background: rgba(59, 130, 246, 0.12); color: #93c5fd; }
.stat-icon-latency { background: rgba(245, 158, 11, 0.12); color: #fcd34d; }
.stat-icon-cpu { background: rgba(239, 68, 68, 0.12); color: #fca5a5; }
.stat-icon-mem { background: rgba(139, 92, 246, 0.12); color: #c4b5fd; }
.stat-icon-track { background: rgba(16, 185, 129, 0.15); color: #6ee7b7; }
.stat-icon-frame { background: rgba(148, 163, 184, 0.12); color: #94a3b8; }

.stat-body {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.stat-label {
  font-size: 10px;
  font-weight: 500;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  margin-bottom: 2px;
}

.stat-value {
  font-size: 20px;
  font-weight: 650;
  color: #e2e8f0;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
  line-height: 1;
}

.stat-unit {
  font-size: 11px;
  font-weight: 400;
  color: #64748b;
  margin-left: 1px;
}

.stat-value.warning {
  color: #fbbf24;
}

.stat-value.highlight {
  color: #6ee7b7;
}
</style>
