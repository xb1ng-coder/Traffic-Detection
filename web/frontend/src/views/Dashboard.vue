<template>
  <div class="dashboard">
    <!-- 顶部栏 -->
    <header class="header">
      <div class="header-left">
        <div class="logo-mark">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="10"/>
            <circle cx="12" cy="12" r="3"/>
            <line x1="12" y1="2" x2="12" y2="6"/>
            <line x1="12" y1="18" x2="12" y2="22"/>
            <line x1="2" y1="12" x2="6" y2="12"/>
            <line x1="18" y1="12" x2="22" y2="12"/>
          </svg>
        </div>
        <h1>Traffic Detection</h1>
        <span class="status-badge" :class="statusClass">{{ statusText }}</span>
      </div>
      <div class="header-right">
        <label class="btn btn-ghost">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
            <polyline points="17 8 12 3 7 8"/>
            <line x1="12" y1="3" x2="12" y2="15"/>
          </svg>
          上传视频
          <input type="file" accept="video/*" @change="handleUpload" hidden />
        </label>
        <select v-model="selectedVideo" class="video-select">
          <option value="">-- 选择视频 --</option>
          <option v-for="v in videos" :key="v.filepath" :value="v.filepath">
            {{ v.filename }} ({{ v.size_mb }}MB)
          </option>
        </select>
        <button class="btn btn-primary" @click="startDetection" :disabled="!selectedVideo || isRunning">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" stroke="none">
            <polygon points="5,3 19,12 5,21"/>
          </svg>
          开始检测
        </button>
        <span v-if="!showConfig && status === 'idle'" class="param-reminder" @click="showConfig = true">请先设置参数</span>
        <button class="btn btn-danger" @click="stopDetection" :disabled="status !== 'running'">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" stroke="none">
            <rect x="4" y="4" width="16" height="16" rx="2"/>
          </svg>
          停止
        </button>
        <button v-if="reportAvailable" class="btn btn-accent" @click="showReport">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
            <polyline points="14 2 14 8 20 8"/>
            <line x1="16" y1="13" x2="8" y2="13"/>
            <line x1="16" y1="17" x2="8" y2="17"/>
          </svg>
          查看报告
        </button>
        <button class="btn btn-ghost" @click="showConfig = !showConfig" :class="{ active: showConfig }">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="3"/>
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
          </svg>
          参数
        </button>
      </div>
    </header>

    <!-- 主体内容 -->
    <div class="main-content">
      <!-- 左侧：视频 -->
      <div class="left-panel">
        <VideoPlayer :is-running="isRunning" />
      </div>

      <!-- 中间：参数配置 -->
      <transition name="slide">
        <div v-if="showConfig" class="config-panel-wrapper">
          <ConfigPanel @params-change="onParamsChange" />
        </div>
      </transition>

      <!-- 右侧：事件 + 性能 + 图表 -->
      <div class="right-panel">
        <StatsPanel :stats="stats" :frame-data="frameData" />
        <EventPanel :events="frameData" />
        <ChartPanel :chart-data="chartData" />
      </div>
    </div>

    <!-- 检测完成弹窗 -->
    <Teleport to="body">
      <transition name="modal-fade">
        <div v-if="showDownloadModal" class="modal-overlay" @click.self="showDownloadModal = false">
          <div class="modal-box">
            <div class="modal-icon-wrap">
              <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="10"/>
                <polyline points="8 12 11 15 16 9"/>
              </svg>
            </div>
            <div class="modal-title">检测已完成</div>
            <div class="modal-desc">检测视频已生成，是否保存到本地？</div>
            <div class="modal-actions">
              <button class="modal-btn modal-btn-cancel" @click="showDownloadModal = false">稍后再说</button>
              <button class="modal-btn modal-btn-confirm" @click="downloadOutputVideo">保存视频</button>
            </div>
          </div>
        </div>
      </transition>
    </Teleport>

    <!-- 检测报告弹窗 -->
    <Teleport to="body">
      <transition name="modal-fade">
        <div v-if="showReportModal" class="modal-overlay" @click.self="showReportModal = false">
          <div class="modal-box report-modal-box">
            <div class="report-modal-header">
              <div class="modal-title">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                  <polyline points="14 2 14 8 20 8"/>
                </svg>
                检测报告
              </div>
              <button class="report-close-btn" @click="showReportModal = false">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                </svg>
              </button>
            </div>
            <div class="report-content">
              <div v-if="reportData" class="report-sections">
                <div class="report-section">
                  <div class="report-section-title">模型信息</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">模型类型</span><span class="report-value">{{ reportData.model_type }}</span></div>
                    <div class="report-item"><span class="report-label">{{ reportData.model_type }} 大小</span><span class="report-value">{{ reportData.model_size.yolo_mb }} MB</span></div>
                    <div class="report-item"><span class="report-label">DeepSORT 大小</span><span class="report-value">{{ reportData.model_size.deepsort_mb }} MB</span></div>
                    <div class="report-item"><span class="report-label">模型总计</span><span class="report-value">{{ reportData.model_size.total_mb }} MB</span></div>
                  </div>
                </div>
                <div class="report-section">
                  <div class="report-section-title">速度与延迟</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">FPS</span><span class="report-value">{{ reportData.speed.fps }}</span></div>
                    <div class="report-item"><span class="report-label">平均推理时间</span><span class="report-value">{{ reportData.speed.avg_inference_ms }} ms</span></div>
                    <div class="report-item"><span class="report-label">平均延迟</span><span class="report-value">{{ reportData.latency.avg_ms }} ms</span></div>
                    <div class="report-item"><span class="report-label">最小延迟</span><span class="report-value">{{ reportData.latency.min_ms }} ms</span></div>
                    <div class="report-item"><span class="report-label">最大延迟</span><span class="report-value">{{ reportData.latency.max_ms }} ms</span></div>
                  </div>
                </div>
                <div class="report-section">
                  <div class="report-section-title">资源占用</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">CPU 平均</span><span class="report-value">{{ reportData.resource.cpu_avg_pct }}%</span></div>
                    <div class="report-item"><span class="report-label">内存 平均</span><span class="report-value">{{ reportData.resource.mem_avg_mb }} MB</span></div>
                    <div class="report-item"><span class="report-label">内存 峰值</span><span class="report-value">{{ reportData.resource.mem_peak_mb }} MB</span></div>
                  </div>
                </div>
                <div class="report-section">
                  <div class="report-section-title">检测统计</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">总帧数</span><span class="report-value">{{ reportData.detection.total_frames }}</span></div>
                    <div class="report-item"><span class="report-label">检出帧数</span><span class="report-value">{{ reportData.detection.frames_with_detection }} ({{ reportData.detection.detection_rate_pct }}%)</span></div>
                    <div class="report-item"><span class="report-label">总检测框数</span><span class="report-value">{{ reportData.detection.total_detections }}</span></div>
                    <div class="report-item"><span class="report-label">平均每帧检测</span><span class="report-value">{{ reportData.detection.avg_det_per_frame }}</span></div>
                    <div class="report-item"><span class="report-label">单帧最大检测</span><span class="report-value">{{ reportData.detection.max_det_per_frame }}</span></div>
                    <div class="report-item"><span class="report-label">跟踪目标总数</span><span class="report-value">{{ reportData.detection.total_track_ids }}</span></div>
                    <div class="report-item"><span class="report-label">检测类别数</span><span class="report-value">{{ reportData.detection.num_classes }}</span></div>
                    <div v-if="reportData.detection.class_detail" class="report-item report-item-wide"><span class="report-label">检测类别</span><span class="report-value">{{ reportData.detection.class_detail }}</span></div>
                  </div>
                </div>
                <div class="report-section">
                  <div class="report-section-title">检测置信度</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">平均</span><span class="report-value">{{ reportData.confidence.avg }}</span></div>
                    <div class="report-item"><span class="report-label">最小</span><span class="report-value">{{ reportData.confidence.min }}</span></div>
                    <div class="report-item"><span class="report-label">最大</span><span class="report-value">{{ reportData.confidence.max }}</span></div>
                  </div>
                </div>
                <div class="report-section">
                  <div class="report-section-title">交通事件统计</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">停车事件</span><span class="report-value">{{ reportData.events.parking }}</span></div>
                    <div class="report-item"><span class="report-label">低速事件</span><span class="report-value">{{ reportData.events.slow }}</span></div>
                    <div class="report-item"><span class="report-label">逆行事件</span><span class="report-value">{{ reportData.events.wrong_way }}</span></div>
                    <div class="report-item"><span class="report-label">入侵事件</span><span class="report-value">{{ reportData.events.intrusion }}</span></div>
                    <div class="report-item"><span class="report-label">拥堵帧数</span><span class="report-value">{{ reportData.events.congestion_frames }}</span></div>
                    <div class="report-item report-item-highlight"><span class="report-label">事件总计</span><span class="report-value">{{ reportData.events.total }}</span></div>
                  </div>
                </div>
                <div v-if="reportData.frame_sampling" class="report-section">
                  <div class="report-section-title">降频采样</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">跳帧间隔</span><span class="report-value">{{ reportData.frame_sampling.skip_frames }}</span></div>
                    <div class="report-item"><span class="report-label">总帧数</span><span class="report-value">{{ reportData.frame_sampling.total_frames }}</span></div>
                    <div class="report-item"><span class="report-label">实际处理帧数</span><span class="report-value">{{ reportData.frame_sampling.processed_frames }}</span></div>
                    <div class="report-item"><span class="report-label">跳过帧数</span><span class="report-value">{{ reportData.frame_sampling.skipped_frames }}</span></div>
                    <div class="report-item"><span class="report-label">跳帧率</span><span class="report-value">{{ reportData.frame_sampling.skip_rate_pct }}%</span></div>
                    <div class="report-item"><span class="report-label">有效帧率比</span><span class="report-value">{{ reportData.frame_sampling.effective_fps_ratio }}</span></div>
                  </div>
                </div>
                <div v-if="reportData.resource_constraint" class="report-section">
                  <div class="report-section-title">资源约束</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">设备预设</span><span class="report-value">{{ reportData.resource_constraint.preset }}</span></div>
                    <div class="report-item"><span class="report-label">最大线程</span><span class="report-value">{{ reportData.resource_constraint.max_threads }}</span></div>
                    <div class="report-item"><span class="report-label">内存上限</span><span class="report-value">{{ reportData.resource_constraint.memory_limit_mb }}MB</span></div>
                    <div class="report-item"><span class="report-label">目标FPS</span><span class="report-value">{{ reportData.resource_constraint.target_fps }}</span></div>
                    <div class="report-item"><span class="report-label">延迟注入</span><span class="report-value">{{ reportData.resource_constraint.delay_per_frame_s }}s/帧</span></div>
                  </div>
                </div>
                <div class="report-section">
                  <div class="report-section-title">总耗时</div>
                  <div class="report-grid">
                    <div class="report-item report-item-highlight"><span class="report-label">总耗时</span><span class="report-value">{{ reportData.total_time_s }} s</span></div>
                  </div>
                </div>
              </div>
              <div v-else class="report-loading">加载中...</div>
            </div>
            <div class="report-modal-footer">
              <button class="modal-btn modal-btn-cancel" @click="showReportModal = false">关闭</button>
              <button class="modal-btn modal-btn-copy" @click="copyReportText">复制文本</button>
            </div>
          </div>
        </div>
      </transition>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import axios from 'axios'
import VideoPlayer from '../components/VideoPlayer.vue'
import StatsPanel from '../components/StatsPanel.vue'
import EventPanel from '../components/EventPanel.vue'
import ChartPanel from '../components/ChartPanel.vue'
import ConfigPanel from '../components/ConfigPanel.vue'

const videos = ref([])
const selectedVideo = ref('')
const status = ref('idle')
const stats = ref({})
const frameData = ref({})
const chartData = ref({
  fps_history: [],
  cpu_history: [],
  track_history: [],
  event_history: [],
})
const showConfig = ref(true)
const detectionParams = ref({})
const showDownloadModal = ref(false)
const showReportModal = ref(false)
const reportAvailable = ref(false)
const reportData = ref(null)
const reportText = ref('')
let eventSource = null
let statsTimer = null

const isRunning = computed(() => status.value === 'running' || status.value === 'stopping')
const statusText = computed(() => {
  const map = { idle: '待命', running: '检测中', stopping: '正在停止...', completed: '已完成', stopped: '已停止', error: '错误' }
  return map[status.value] || status.value
})
const statusClass = computed(() => `status-${status.value === 'stopping' ? 'running' : status.value}`)

async function fetchVideos() {
  try {
    const res = await axios.get('/api/videos')
    videos.value = res.data.videos
  } catch (e) {
    console.error('获取视频列表失败', e)
  }
}

async function handleUpload(e) {
  const file = e.target.files[0]
  if (!file) return
  const formData = new FormData()
  formData.append('file', file)
  try {
    const res = await axios.post('/api/upload', formData)
    alert(`上传成功: ${res.data.filename}`)
    await fetchVideos()
    selectedVideo.value = res.data.filepath
  } catch (e) {
    alert('上传失败: ' + (e.response?.data?.error || e.message))
  }
}

function onParamsChange(params) {
  detectionParams.value = params
}

async function startDetection() {
  if (!selectedVideo.value) return
  try {
    const payload = {
      video_path: selectedVideo.value,
      ...detectionParams.value,
    }
    await axios.post('/api/detection/start', payload)
    connectSSE()
    startStatsPolling()
  } catch (e) {
    alert('启动失败: ' + (e.response?.data?.error || e.message))
  }
}

async function stopDetection() {
  if (status.value !== 'running') return
  status.value = 'stopping'
  try {
    await axios.post('/api/detection/stop')
  } catch (e) {
    console.error('停止失败', e)
    fetchStatus()
  }
}

async function fetchStatus() {
  try {
    const res = await axios.get('/api/detection/status')
    status.value = res.data.status
    stats.value = res.data.stats
    reportAvailable.value = res.data.report_available || false
    if (res.data.error_msg) {
      console.error('检测错误:', res.data.error_msg)
    }
  } catch (e) {
    console.error('获取状态失败', e)
  }
}

async function fetchStats() {
  try {
    const res = await axios.get('/api/detection/stats')
    stats.value = res.data.stats
    chartData.value = res.data.chart_data
    frameData.value = res.data.events
  } catch (e) {
    // ignore
  }
}

function connectSSE() {
  if (eventSource) eventSource.close()
  eventSource = new EventSource('/api/stream/events')
  eventSource.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data)
      if (data.type === 'detection_end') {
        status.value = data.status
        stopStatsPolling()
        if (eventSource) {
          eventSource.close()
          eventSource = null
        }
        if (data.report_available) {
          reportAvailable.value = true
        }
        if (data.status === 'completed' && data.output_video_available) {
          showDownloadModal.value = true
        }
        return
      }
      frameData.value = data
      status.value = 'running'
    } catch (err) {
      // ignore
    }
  }
  eventSource.onerror = () => {
    if (eventSource) {
      eventSource.close()
      eventSource = null
    }
    fetchStatus()
  }
}

function startStatsPolling() {
  stopStatsPolling()
  statsTimer = setInterval(fetchStats, 2000)
}

function stopStatsPolling() {
  if (statsTimer) {
    clearInterval(statsTimer)
    statsTimer = null
  }
}

function downloadOutputVideo() {
  window.open('/api/detection/output-video', '_blank')
  showDownloadModal.value = false
}

async function showReport() {
  try {
    const res = await axios.get('/api/detection/report')
    reportData.value = res.data.report
    reportText.value = res.data.report_text
    showReportModal.value = true
  } catch (e) {
    alert('获取报告失败: ' + (e.response?.data?.error || e.message))
  }
}

async function copyReportText() {
  if (!reportText.value) {
    try {
      const res = await axios.get('/api/detection/report')
      reportText.value = res.data.report_text
    } catch (e) {
      alert('获取报告失败: ' + (e.response?.data?.error || e.message))
      return
    }
  }
  try {
    await navigator.clipboard.writeText(reportText.value)
  } catch {
    const textarea = document.createElement('textarea')
    textarea.value = reportText.value
    document.body.appendChild(textarea)
    textarea.select()
    document.execCommand('copy')
    document.body.removeChild(textarea)
  }
}

onMounted(() => {
  fetchVideos()
  fetchStatus()
})

onUnmounted(() => {
  if (eventSource) eventSource.close()
  stopStatsPolling()
})
</script>

<style scoped>
.dashboard {
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
}

/* ── Header (glass) ── */
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  height: 54px;
  background: rgba(15, 15, 26, 0.75);
  backdrop-filter: blur(20px) saturate(140%);
  -webkit-backdrop-filter: blur(20px) saturate(140%);
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  flex-shrink: 0;
  position: relative;
  z-index: 10;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.logo-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.2), rgba(139, 92, 246, 0.2));
  color: #93c5fd;
  flex-shrink: 0;
}

.header-left h1 {
  font-size: 15px;
  font-weight: 600;
  color: #f1f5f9;
  letter-spacing: -0.01em;
}

.status-badge {
  padding: 2px 10px;
  border-radius: 10px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.status-idle { background: rgba(255,255,255,0.06); color: #94a3b8; }
.status-running { background: rgba(16, 185, 129, 0.15); color: #6ee7b7; animation: pulse 2s infinite; }
.status-stopping { background: rgba(245, 158, 11, 0.15); color: #fcd34d; animation: pulse 1s infinite; }
.status-completed { background: rgba(59, 130, 246, 0.15); color: #93c5fd; }
.status-stopped { background: rgba(255,255,255,0.06); color: #94a3b8; }
.status-error { background: rgba(239, 68, 68, 0.15); color: #fca5a5; }

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

/* ── Buttons ── */
.btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 7px 14px;
  border: none;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
  white-space: nowrap;
  letter-spacing: 0.01em;
  line-height: 1;
}
.btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.btn-ghost {
  background: rgba(255,255,255,0.04);
  color: #94a3b8;
  border: 1px solid rgba(255,255,255,0.06);
}
.btn-ghost:hover {
  background: rgba(255,255,255,0.08);
  border-color: rgba(255,255,255,0.12);
  color: #e2e8f0;
}
.btn-ghost.active {
  background: rgba(255,255,255,0.08);
  border-color: rgba(255,255,255,0.14);
  color: #e2e8f0;
}

.btn-primary {
  background: #3b82f6;
  color: #fff;
  box-shadow: 0 2px 8px rgba(59, 130, 246, 0.25);
}
.btn-primary:hover:not(:disabled) {
  background: #2563eb;
  box-shadow: 0 4px 16px rgba(59, 130, 246, 0.35);
  transform: translateY(-1px);
}

.btn-danger {
  background: rgba(239, 68, 68, 0.15);
  color: #fca5a5;
  border: 1px solid rgba(239, 68, 68, 0.2);
}
.btn-danger:hover:not(:disabled) {
  background: rgba(239, 68, 68, 0.25);
  border-color: rgba(239, 68, 68, 0.35);
}

.btn-accent {
  background: rgba(139, 92, 246, 0.15);
  color: #c4b5fd;
  border: 1px solid rgba(139, 92, 246, 0.2);
}
.btn-accent:hover {
  background: rgba(139, 92, 246, 0.25);
  border-color: rgba(139, 92, 246, 0.35);
}

.param-reminder {
  font-size: 11px;
  color: #fbbf24;
  cursor: pointer;
  white-space: nowrap;
  animation: reminder-blink 2s ease-in-out infinite;
  font-weight: 500;
}
.param-reminder:hover {
  color: #fcd34d;
  text-decoration: underline;
}
@keyframes reminder-blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.4; }
}

.video-select {
  padding: 7px 28px 7px 12px;
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 10px;
  color: #e2e8f0;
  font-size: 13px;
  min-width: 170px;
  cursor: pointer;
  outline: none;
  -webkit-appearance: none;
  appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M0 0l5 6 5-6z' fill='%2364748b'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 10px center;
  transition: all 0.2s;
}
.video-select:hover {
  border-color: rgba(255,255,255,0.14);
}
.video-select:focus {
  border-color: rgba(59, 130, 246, 0.4);
}
.video-select option {
  background: #1a1a2e;
  color: #e2e8f0;
}

/* ── Main Content ── */
.main-content {
  display: flex;
  flex: 1;
  overflow: hidden;
  gap: 0;
}

.left-panel {
  flex: 2;
  display: flex;
  flex-direction: column;
  min-width: 0;
  border-right: 1px solid rgba(255,255,255,0.05);
  background: #060610;
}

.config-panel-wrapper {
  flex: 0 0 286px;
  min-width: 286px;
  max-width: 320px;
  display: flex;
  flex-direction: column;
  border-right: 1px solid rgba(255,255,255,0.05);
  overflow: hidden;
  background: rgba(11, 11, 24, 0.5);
}

.slide-enter-active,
.slide-leave-active {
  transition: all 0.3s ease;
}
.slide-enter-from,
.slide-leave-to {
  flex: 0 0 0;
  min-width: 0;
  max-width: 0;
  opacity: 0;
  padding: 0;
  overflow: hidden;
}

.right-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px;
  overflow-y: auto;
  min-width: 330px;
  max-width: 430px;
}

/* ── Modals ── */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.55);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10000;
}
.modal-box {
  background: rgba(22, 22, 36, 0.9);
  backdrop-filter: blur(24px) saturate(160%);
  -webkit-backdrop-filter: blur(24px) saturate(160%);
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 20px;
  padding: 36px 40px;
  text-align: center;
  min-width: 360px;
  box-shadow:
    0 24px 64px rgba(0, 0, 0, 0.4),
    0 0 0 1px rgba(255,255,255,0.04) inset;
}
.modal-icon-wrap {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  border-radius: 16px;
  background: linear-gradient(135deg, rgba(16, 185, 129, 0.2), rgba(16, 185, 129, 0.08));
  color: #6ee7b7;
  margin-bottom: 16px;
}
.modal-title {
  font-size: 18px;
  font-weight: 600;
  color: #f1f5f9;
  margin-bottom: 8px;
  letter-spacing: -0.01em;
}
.modal-desc {
  font-size: 14px;
  color: #94a3b8;
  margin-bottom: 28px;
}
.modal-actions {
  display: flex;
  gap: 10px;
  justify-content: center;
}
.modal-btn {
  padding: 9px 24px;
  border: none;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}
.modal-btn-cancel {
  background: rgba(255,255,255,0.06);
  color: #94a3b8;
}
.modal-btn-cancel:hover {
  background: rgba(255,255,255,0.1);
  color: #e2e8f0;
}
.modal-btn-confirm {
  background: #10b981;
  color: #fff;
  box-shadow: 0 2px 8px rgba(16, 185, 129, 0.25);
}
.modal-btn-confirm:hover {
  background: #059669;
  box-shadow: 0 4px 16px rgba(16, 185, 129, 0.35);
}
.modal-fade-enter-active,
.modal-fade-leave-active {
  transition: opacity 0.2s ease;
}
.modal-fade-enter-from,
.modal-fade-leave-to {
  opacity: 0;
}

/* ── Report Modal ── */
.report-modal-box {
  min-width: 520px;
  max-width: 680px;
  max-height: 80vh;
  display: flex;
  flex-direction: column;
  text-align: left;
  padding: 0;
}
.report-modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 28px;
  border-bottom: 1px solid rgba(255,255,255,0.06);
}
.report-modal-header .modal-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 0;
  font-size: 15px;
  color: #f1f5f9;
}
.report-close-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 6px;
  border-radius: 8px;
  transition: all 0.15s;
}
.report-close-btn:hover {
  color: #e2e8f0;
  background: rgba(255,255,255,0.06);
}
.report-content {
  flex: 1;
  overflow-y: auto;
  padding: 20px 28px;
}
.report-sections {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.report-section {
  background: rgba(255,255,255,0.02);
  border: 1px solid rgba(255,255,255,0.04);
  border-radius: 12px;
  padding: 16px 20px;
}
.report-section-title {
  font-size: 11px;
  font-weight: 600;
  color: #94a3b8;
  margin-bottom: 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid rgba(255,255,255,0.04);
  text-transform: uppercase;
  letter-spacing: 0.06em;
}
.report-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px 16px;
}
.report-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 3px 0;
}
.report-item-wide {
  grid-column: 1 / -1;
}
.report-item-highlight .report-value {
  color: #6ee7b7;
  font-weight: 600;
}
.report-label {
  font-size: 12px;
  color: #64748b;
}
.report-value {
  font-size: 12px;
  color: #e2e8f0;
  font-weight: 500;
}
.report-loading {
  text-align: center;
  color: #64748b;
  padding: 40px 0;
}
.report-modal-footer {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  padding: 16px 28px;
  border-top: 1px solid rgba(255,255,255,0.06);
}
.modal-btn-copy {
  background: rgba(59, 130, 246, 0.15);
  color: #93c5fd;
  border: 1px solid rgba(59, 130, 246, 0.2);
}
.modal-btn-copy:hover {
  background: rgba(59, 130, 246, 0.25);
}
</style>
