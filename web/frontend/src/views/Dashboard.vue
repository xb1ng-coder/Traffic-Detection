<template>
  <div class="dashboard">
    <!-- 顶部栏 -->
    <header class="header">
      <div class="header-left">
        <h1>交通事件检测系统</h1>
        <span class="status-badge" :class="statusClass">{{ statusText }}</span>
      </div>
      <div class="header-right">
        <label class="upload-btn">
          📁 上传视频
          <input type="file" accept="video/*" @change="handleUpload" hidden />
        </label>
        <select v-model="selectedVideo" class="video-select">
          <option value="">-- 选择视频 --</option>
          <option v-for="v in videos" :key="v.filepath" :value="v.filepath">
            {{ v.filename }} ({{ v.size_mb }}MB)
          </option>
        </select>
        <button class="btn btn-start" @click="startDetection" :disabled="!selectedVideo || isRunning">
          ▶ 开始检测
        </button>
        <span v-if="!showConfig && status === 'idle'" class="param-reminder" @click="showConfig = true">请先设置参数</span>
        <button class="btn btn-stop" @click="stopDetection" :disabled="status !== 'running'">
          ■ 停止
        </button>
        <button v-if="reportAvailable" class="btn btn-report" @click="showReport">
          📋 查看报告
        </button>
        <button class="btn btn-config" @click="showConfig = !showConfig" :class="{ active: showConfig }">
          ⚙ 参数
        </button>
      </div>
    </header>

    <!-- 主体内容 -->
    <div class="main-content">
      <!-- 左侧：视频 -->
      <div class="left-panel">
        <VideoPlayer :is-running="isRunning" />
      </div>

      <!-- 中间：参数配置（可收起） -->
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

    <!-- 检测完成 - 下载视频弹窗 -->
    <Teleport to="body">
      <transition name="modal-fade">
        <div v-if="showDownloadModal" class="modal-overlay" @click.self="showDownloadModal = false">
          <div class="modal-box">
            <div class="modal-icon">🎬</div>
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
              <div class="modal-title">📋 检测报告</div>
              <button class="report-close-btn" @click="showReportModal = false">✕</button>
            </div>
            <div class="report-content">
              <div v-if="reportData" class="report-sections">
                <!-- 模型信息 -->
                <div class="report-section">
                  <div class="report-section-title">模型信息</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">模型类型</span><span class="report-value">{{ reportData.model_type }}</span></div>
                    <div class="report-item"><span class="report-label">{{ reportData.model_type }} 大小</span><span class="report-value">{{ reportData.model_size.yolo_mb }} MB</span></div>
                    <div class="report-item"><span class="report-label">DeepSORT 大小</span><span class="report-value">{{ reportData.model_size.deepsort_mb }} MB</span></div>
                    <div class="report-item"><span class="report-label">模型总计</span><span class="report-value">{{ reportData.model_size.total_mb }} MB</span></div>
                  </div>
                </div>
                <!-- 速度与延迟 -->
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
                <!-- 资源占用 -->
                <div class="report-section">
                  <div class="report-section-title">资源占用</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">CPU 平均</span><span class="report-value">{{ reportData.resource.cpu_avg_pct }}%</span></div>
                    <div class="report-item"><span class="report-label">内存 平均</span><span class="report-value">{{ reportData.resource.mem_avg_mb }} MB</span></div>
                    <div class="report-item"><span class="report-label">内存 峰值</span><span class="report-value">{{ reportData.resource.mem_peak_mb }} MB</span></div>
                  </div>
                </div>
                <!-- 检测统计 -->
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
                <!-- 置信度 -->
                <div class="report-section">
                  <div class="report-section-title">检测置信度</div>
                  <div class="report-grid">
                    <div class="report-item"><span class="report-label">平均</span><span class="report-value">{{ reportData.confidence.avg }}</span></div>
                    <div class="report-item"><span class="report-label">最小</span><span class="report-value">{{ reportData.confidence.min }}</span></div>
                    <div class="report-item"><span class="report-label">最大</span><span class="report-value">{{ reportData.confidence.max }}</span></div>
                  </div>
                </div>
                <!-- 交通事件 -->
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
                <!-- 降频采样（可选） -->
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
                <!-- 资源约束（可选） -->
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
                <!-- 总耗时 -->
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
  // 乐观更新：立即切换为停止中状态，防止重复点击
  status.value = 'stopping'
  try {
    await axios.post('/api/detection/stop')
  } catch (e) {
    console.error('停止失败', e)
    // 失败时回退状态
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
        // 关闭 SSE 连接
        if (eventSource) {
          eventSource.close()
          eventSource = null
        }
        // 同步报告可用状态
        if (data.report_available) {
          reportAvailable.value = true
        }
        // 检测完成（非手动停止）且勾选了保存视频，弹出下载提示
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
  // 如果还没加载过报告，先获取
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
    // fallback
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

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 20px;
  background: linear-gradient(135deg, #1a2a3a 0%, #0f1923 100%);
  border-bottom: 1px solid #2a3a4a;
  flex-shrink: 0;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.header-left h1 {
  font-size: 18px;
  font-weight: 600;
  background: linear-gradient(90deg, #4fc3f7, #81d4fa);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.status-badge {
  padding: 3px 10px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 600;
}
.status-idle { background: #37474f; color: #90a4ae; }
.status-running { background: #1b5e20; color: #69f0ae; animation: pulse 1.5s infinite; }
.status-stopping { background: #e65100; color: #ffcc80; animation: pulse 1s infinite; }
.status-completed { background: #0d47a1; color: #64b5f6; }
.status-stopped { background: #4e342e; color: #bcaaa4; }
.status-error { background: #b71c1c; color: #ef9a9a; }

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.6; }
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.upload-btn {
  padding: 6px 14px;
  background: #1a2a3a;
  border: 1px solid #3a4a5a;
  border-radius: 6px;
  color: #81d4fa;
  cursor: pointer;
  font-size: 13px;
  transition: all 0.2s;
}
.upload-btn:hover {
  background: #2a3a4a;
  border-color: #4fc3f7;
}

.video-select {
  padding: 6px 10px;
  background: #1a2a3a;
  border: 1px solid #3a4a5a;
  border-radius: 6px;
  color: #e0e6ed;
  font-size: 13px;
  min-width: 180px;
}
.video-select option {
  background: #1a2a3a;
}

.btn {
  padding: 6px 16px;
  border: none;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}
.btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
.btn-start {
  background: #1b5e20;
  color: #69f0ae;
}
.btn-start:hover:not(:disabled) {
  background: #2e7d32;
}
.btn-stop {
  background: #b71c1c;
  color: #ef9a9a;
}
.btn-stop:hover:not(:disabled) {
  background: #c62828;
}
.btn-config {
  background: #1a2a3a;
  color: #81d4fa;
  border: 1px solid #3a4a5a;
}
.btn-config:hover {
  background: #2a3a4a;
  border-color: #4fc3f7;
}
.btn-config.active {
  background: #2a3a4a;
  border-color: #4fc3f7;
}
.btn-report {
  background: #0d47a1;
  color: #64b5f6;
}
.btn-report:hover {
  background: #1565c0;
}

.param-reminder {
  font-size: 11px;
  color: #ffa726;
  cursor: pointer;
  white-space: nowrap;
  animation: reminder-blink 2s ease-in-out infinite;
  transition: color 0.2s;
}
.param-reminder:hover {
  color: #ffb74d;
  text-decoration: underline;
}
@keyframes reminder-blink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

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
  border-right: 1px solid #2a3a4a;
}

.config-panel-wrapper {
  flex: 0 0 280px;
  min-width: 280px;
  max-width: 320px;
  display: flex;
  flex-direction: column;
  border-right: 1px solid #2a3a4a;
  overflow: hidden;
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
  gap: 8px;
  padding: 8px;
  overflow-y: auto;
  min-width: 320px;
  max-width: 420px;
}

/* 下载弹窗 */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10000;
}
.modal-box {
  background: #1a2a3a;
  border: 1px solid #2a3a4a;
  border-radius: 12px;
  padding: 28px 32px;
  text-align: center;
  min-width: 320px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5);
}
.modal-icon {
  font-size: 36px;
  margin-bottom: 12px;
}
.modal-title {
  font-size: 16px;
  font-weight: 600;
  color: #e0e6ed;
  margin-bottom: 8px;
}
.modal-desc {
  font-size: 13px;
  color: #90a4ae;
  margin-bottom: 20px;
}
.modal-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
}
.modal-btn {
  padding: 8px 24px;
  border: none;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}
.modal-btn-cancel {
  background: #2a3a4a;
  color: #90a4ae;
}
.modal-btn-cancel:hover {
  background: #3a4a5a;
  color: #c8d6e5;
}
.modal-btn-confirm {
  background: #1b5e20;
  color: #69f0ae;
}
.modal-btn-confirm:hover {
  background: #2e7d32;
}
.modal-fade-enter-active,
.modal-fade-leave-active {
  transition: opacity 0.2s ease;
}
.modal-fade-enter-from,
.modal-fade-leave-to {
  opacity: 0;
}

/* 报告弹窗 */
.report-modal-box {
  min-width: 480px;
  max-width: 640px;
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
  padding: 16px 24px;
  border-bottom: 1px solid #2a3a4a;
}
.report-modal-header .modal-title {
  margin-bottom: 0;
  font-size: 16px;
}
.report-close-btn {
  background: none;
  border: none;
  color: #90a4ae;
  font-size: 16px;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 4px;
  transition: all 0.2s;
}
.report-close-btn:hover {
  color: #e0e6ed;
  background: #2a3a4a;
}
.report-content {
  flex: 1;
  overflow-y: auto;
  padding: 16px 24px;
}
.report-sections {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.report-section {
  background: #0f1923;
  border: 1px solid #1a2a3a;
  border-radius: 8px;
  padding: 12px 16px;
}
.report-section-title {
  font-size: 13px;
  font-weight: 600;
  color: #4fc3f7;
  margin-bottom: 8px;
  padding-bottom: 6px;
  border-bottom: 1px solid #1a2a3a;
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
  color: #69f0ae;
  font-weight: 700;
}
.report-label {
  font-size: 12px;
  color: #90a4ae;
}
.report-value {
  font-size: 12px;
  color: #e0e6ed;
  font-weight: 500;
}
.report-loading {
  text-align: center;
  color: #90a4ae;
  padding: 40px 0;
}
.report-modal-footer {
  display: flex;
  gap: 12px;
  justify-content: flex-end;
  padding: 12px 24px;
  border-top: 1px solid #2a3a4a;
}
.modal-btn-copy {
  background: #0d47a1;
  color: #64b5f6;
}
.modal-btn-copy:hover {
  background: #1565c0;
}
</style>
