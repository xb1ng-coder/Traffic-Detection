<template>
  <div class="config-panel">
    <div class="panel-title">
      <span class="title-text">检测参数设置</span>
      <button class="btn-reset" @click="resetAll" title="恢复全部默认值">
        <span class="reset-icon">↺</span> 重置
      </button>
    </div>
    <div class="param-hint">参数将在启动检测时生效，请先完成配置再开始检测</div>
    <div class="save-video-option">
      <label class="save-video-label">
        <input type="checkbox" v-model="saveVideo" class="save-video-checkbox" />
        <span class="save-video-text">保存检测视频</span>
      </label>
      <span class="param-tip" style="margin-left: 4px;"
        @mouseenter="showTip($event, '勾选后，检测完成时将自动弹出下载提示，可保存带标注的检测视频')"
        @mouseleave="hideTip">?</span>
    </div>
    <div class="param-sections">
      <div v-for="(section, sectionKey) in paramDefs" :key="sectionKey" class="param-section">
        <div class="section-header" @click="toggleSection(sectionKey)">
          <span class="section-label">{{ section.label }}</span>
          <span class="section-arrow" :class="{ collapsed: collapsedSections[sectionKey] }">▾</span>
        </div>
        <transition name="section-expand">
          <div v-show="!collapsedSections[sectionKey]" class="section-body">
            <div v-for="(param, paramKey) in section.params" :key="paramKey" class="param-item">
              <div class="param-label-row">
                <label class="param-label">{{ param.label }}</label>
                <span v-if="param.description" class="param-tip"
                  @mouseenter="showTip($event, param.description)"
                  @mouseleave="hideTip">?</span>
              </div>

              <!-- select -->
              <div v-if="param.type === 'select'" class="control-wrap">
                <select v-model="form[paramKey]" class="param-select">
                  <option v-for="opt in param.options" :key="opt.value" :value="opt.value">
                    {{ opt.label }}
                  </option>
                </select>
              </div>

              <!-- slider -->
              <div v-else-if="param.type === 'slider'" class="control-wrap slider-wrap">
                <div class="slider-track-wrap">
                  <div class="slider-fill" :style="{ width: sliderPercent(paramKey, param) + '%' }"></div>
                  <input
                    type="range"
                    :min="param.min"
                    :max="param.max"
                    :step="param.step || 0.01"
                    v-model.number="form[paramKey]"
                    class="param-slider"
                  />
                </div>
                <span class="slider-value">{{ formatSlider(form[paramKey], param) }}</span>
              </div>

              <!-- number -->
              <div v-else-if="param.type === 'number'" class="control-wrap number-wrap">
                <button class="num-btn" @click="stepValue(paramKey, param, -1)" :disabled="form[paramKey] <= (param.min ?? -Infinity)">−</button>
                <input
                  type="number"
                  :min="param.min"
                  :max="param.max"
                  :step="param.step || 1"
                  v-model.number="form[paramKey]"
                  class="param-input number-input"
                />
                <button class="num-btn" @click="stepValue(paramKey, param, 1)" :disabled="form[paramKey] >= (param.max ?? Infinity)">+</button>
              </div>

              <!-- text -->
              <div v-else-if="param.type === 'text'" class="control-wrap">
                <input
                  type="text"
                  v-model="form[paramKey]"
                  class="param-input"
                  :placeholder="param.placeholder || ''"
                />
              </div>
            </div>
          </div>
        </transition>
      </div>
    </div>

    <!-- Tooltip 渲染到 body，避免被 overflow 裁剪 -->
    <Teleport to="body">
      <transition name="tip-fade">
        <div v-if="tipVisible" class="tip-popup-global" :style="tipStyle">{{ tipText }}</div>
      </transition>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, reactive, watch, onMounted } from 'vue'
import axios from 'axios'

const emit = defineEmits(['paramsChange'])

const paramDefs = ref({})
const defaults = reactive({})

// 显式定义分组显示顺序
const SECTION_ORDER = ['model', 'parking', 'congestion', 'wrong_way', 'intrusion', 'resource']

const collapsedSections = reactive({})
const form = reactive({})
const saveVideo = ref(false)

// Tooltip 状态
const tipVisible = ref(false)
const tipText = ref('')
const tipStyle = ref({})

async function fetchParamDefs() {
  try {
    const res = await axios.get('/api/detection/params')
    const raw = res.data
    const ordered = {}
    for (const key of SECTION_ORDER) {
      if (raw[key]) ordered[key] = raw[key]
    }
    for (const key of Object.keys(raw)) {
      if (!ordered[key]) ordered[key] = raw[key]
    }
    paramDefs.value = ordered
    for (const [, section] of Object.entries(ordered)) {
      for (const [key, param] of Object.entries(section.params)) {
        const defVal = param.default !== null && param.default !== undefined ? param.default : ''
        form[key] = defVal
        defaults[key] = defVal
      }
    }
    emitParams()
  } catch (e) {
    console.error('获取参数配置失败', e)
  }
}

function toggleSection(key) {
  collapsedSections[key] = !collapsedSections[key]
}

function showTip(event, text) {
  const rect = event.target.getBoundingClientRect()
  tipText.value = text
  tipVisible.value = true
  // 先设一个临时位置，计算后再调整
  const left = Math.max(8, Math.min(rect.left, window.innerWidth - 220))
  const top = rect.top - 8
  tipStyle.value = {
    left: left + 'px',
    bottom: (window.innerHeight - top) + 'px',
  }
}

function hideTip() {
  tipVisible.value = false
}

function sliderPercent(paramKey, param) {
  const val = form[paramKey]
  if (val === '' || val === null || val === undefined) return 0
  const min = param.min ?? 0
  const max = param.max ?? 1
  return ((val - min) / (max - min)) * 100
}

function formatSlider(val, param) {
  if (val === '' || val === null || val === undefined) return '-'
  return Number(val).toFixed(param.step && param.step < 1 ? 2 : 0)
}

function stepValue(paramKey, param, direction) {
  const step = param.step || 1
  const min = param.min ?? -Infinity
  const max = param.max ?? Infinity
  let val = (form[paramKey] ?? 0) + step * direction
  val = Math.min(max, Math.max(min, val))
  form[paramKey] = val
}

function resetAll() {
  for (const [key, val] of Object.entries(defaults)) {
    form[key] = val
  }
  saveVideo.value = false
  emitParams()
}

function emitParams() {
  const params = {}
  for (const [key, val] of Object.entries(form)) {
    if (val === '' || val === null || val === undefined) continue
    if (key === 'wrong_way_direction' && val === '') continue
    if (key === 'device_preset' && val === '') continue
    params[key] = val
  }
  params.save_video = saveVideo.value
  emit('paramsChange', params)
}

watch(form, () => {
  emitParams()
}, { deep: true })

watch(saveVideo, () => {
  emitParams()
})

onMounted(() => {
  fetchParamDefs()
})
</script>

<style scoped>
.config-panel {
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
  padding-bottom: 8px;
  border-bottom: 1px solid #2a3a4a;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.title-text {
  display: flex;
  align-items: center;
  gap: 6px;
}

.btn-reset {
  display: flex;
  align-items: center;
  gap: 3px;
  background: rgba(79, 195, 247, 0.08);
  border: 1px solid #3a4a5a;
  color: #81d4fa;
  border-radius: 4px;
  padding: 3px 10px;
  font-size: 11px;
  cursor: pointer;
  transition: all 0.2s;
}
.btn-reset:hover {
  background: rgba(79, 195, 247, 0.15);
  border-color: #4fc3f7;
}
.reset-icon {
  font-size: 12px;
}

.param-hint {
  font-size: 11px;
  color: #ffa726;
  background: rgba(255, 167, 38, 0.08);
  border: 1px solid rgba(255, 167, 38, 0.2);
  border-radius: 5px;
  padding: 6px 10px;
  margin-bottom: 8px;
  line-height: 1.5;
}

.save-video-option {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 8px;
  padding: 6px 10px;
  background: rgba(15, 25, 35, 0.5);
  border: 1px solid #2a3a4a;
  border-radius: 6px;
}
.save-video-label {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  user-select: none;
}
.save-video-checkbox {
  width: 15px;
  height: 15px;
  accent-color: #4fc3f7;
  cursor: pointer;
}
.save-video-text {
  font-size: 12px;
  color: #c8d6e5;
  font-weight: 500;
}

.param-sections {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
  scrollbar-width: thin;
  scrollbar-color: #2a3a4a transparent;
}
.param-sections::-webkit-scrollbar {
  width: 4px;
}
.param-sections::-webkit-scrollbar-track {
  background: transparent;
}
.param-sections::-webkit-scrollbar-thumb {
  background: #2a3a4a;
  border-radius: 2px;
}

.param-section {
  margin-bottom: 2px;
  border-radius: 6px;
  overflow: hidden;
}

.section-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  cursor: pointer;
  border-radius: 6px;
  transition: all 0.2s;
  user-select: none;
}
.section-header:hover {
  background: rgba(79, 195, 247, 0.06);
}

.section-arrow {
  font-size: 12px;
  color: #5a6a7a;
  margin-left: auto;
  transition: transform 0.25s ease;
}
.section-arrow.collapsed {
  transform: rotate(-90deg);
}

.section-label {
  font-size: 12px;
  font-weight: 600;
  color: #c8d6e5;
}

.section-body {
  padding: 4px 10px 10px;
  overflow: hidden;
}

/* section expand/collapse transition */
.section-expand-enter-active,
.section-expand-leave-active {
  transition: max-height 0.25s ease, opacity 0.2s ease;
  max-height: 600px;
}
.section-expand-enter-from,
.section-expand-leave-to {
  max-height: 0;
  opacity: 0;
  padding-top: 0;
  padding-bottom: 0;
}

.param-item {
  margin-bottom: 10px;
  padding: 6px 8px;
  border-radius: 6px;
  background: rgba(15, 25, 35, 0.5);
  border: 1px solid transparent;
  transition: all 0.2s;
}
.param-item:hover {
  border-color: #2a3a4a;
}

.param-label-row {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-bottom: 6px;
}

.param-label {
  font-size: 11px;
  color: #90a4ae;
  font-weight: 500;
}

.param-tip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #2a3a4a;
  color: #7a8a9a;
  font-size: 9px;
  cursor: help;
  flex-shrink: 0;
  transition: all 0.2s;
}
.param-tip:hover {
  background: #3a4a5a;
  color: #b0bec5;
}

/* 全局 Tooltip（通过 Teleport 渲染到 body，不被 overflow 裁剪） */
.tip-popup-global {
  position: fixed;
  background: #2a3a4a;
  color: #c8d6e5;
  font-size: 11px;
  line-height: 1.4;
  padding: 8px 12px;
  border-radius: 6px;
  white-space: normal;
  width: 220px;
  z-index: 99999;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.5);
  pointer-events: none;
}
.tip-popup-global::after {
  content: '';
  position: absolute;
  top: 100%;
  left: 20px;
  border: 5px solid transparent;
  border-top-color: #2a3a4a;
}

.tip-fade-enter-active,
.tip-fade-leave-active {
  transition: opacity 0.15s ease;
}
.tip-fade-enter-from,
.tip-fade-leave-to {
  opacity: 0;
}

.control-wrap {
  width: 100%;
}

.param-select {
  width: 100%;
  padding: 6px 10px;
  background: #0f1923;
  border: 1px solid #2a3a4a;
  border-radius: 5px;
  color: #e0e6ed;
  font-size: 11px;
  outline: none;
  transition: all 0.2s;
  cursor: pointer;
  -webkit-appearance: none;
  appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M0 0l5 6 5-6z' fill='%237a8a9a'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 8px center;
  padding-right: 24px;
}
.param-select:focus {
  border-color: #4fc3f7;
  box-shadow: 0 0 0 2px rgba(79, 195, 247, 0.12);
}
.param-select option {
  background: #0f1923;
}

.param-input {
  width: 100%;
  padding: 6px 10px;
  background: #0f1923;
  border: 1px solid #2a3a4a;
  border-radius: 5px;
  color: #e0e6ed;
  font-size: 11px;
  outline: none;
  transition: all 0.2s;
}
.param-input:focus {
  border-color: #4fc3f7;
  box-shadow: 0 0 0 2px rgba(79, 195, 247, 0.12);
}

/* Slider */
.slider-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
}

.slider-track-wrap {
  flex: 1;
  position: relative;
  height: 20px;
  display: flex;
  align-items: center;
}

.slider-fill {
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  height: 4px;
  background: linear-gradient(90deg, #4fc3f7, #81d4fa);
  border-radius: 2px;
  pointer-events: none;
  transition: width 0.05s;
}

.param-slider {
  width: 100%;
  -webkit-appearance: none;
  appearance: none;
  height: 4px;
  background: #2a3a4a;
  border-radius: 2px;
  outline: none;
  position: relative;
  z-index: 1;
}
.param-slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #4fc3f7;
  cursor: pointer;
  transition: transform 0.15s, box-shadow 0.15s;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.3);
  position: relative;
  z-index: 2;
}
.param-slider::-webkit-slider-thumb:hover {
  transform: scale(1.25);
  box-shadow: 0 0 8px rgba(79, 195, 247, 0.4);
}
.param-slider::-webkit-slider-thumb:active {
  transform: scale(1.15);
  box-shadow: 0 0 12px rgba(79, 195, 247, 0.5);
}

.slider-value {
  min-width: 40px;
  text-align: right;
  font-size: 12px;
  color: #4fc3f7;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  background: rgba(79, 195, 247, 0.08);
  padding: 2px 6px;
  border-radius: 4px;
}

/* Number input with +/- buttons */
.number-wrap {
  display: flex;
  align-items: center;
  gap: 0;
}

.num-btn {
  width: 28px;
  height: 28px;
  background: #0f1923;
  border: 1px solid #2a3a4a;
  color: #81d4fa;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s;
  flex-shrink: 0;
}
.num-btn:hover:not(:disabled) {
  background: #1a2a3a;
  border-color: #4fc3f7;
  color: #4fc3f7;
}
.num-btn:active:not(:disabled) {
  background: rgba(79, 195, 247, 0.15);
}
.num-btn:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}
.num-btn:first-child {
  border-radius: 5px 0 0 5px;
}
.num-btn:last-child {
  border-radius: 0 5px 5px 0;
}

.number-input {
  border-radius: 0 !important;
  text-align: center;
  border-left: none !important;
  border-right: none !important;
  -moz-appearance: textfield;
}
.number-input::-webkit-inner-spin-button,
.number-input::-webkit-outer-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
</style>
