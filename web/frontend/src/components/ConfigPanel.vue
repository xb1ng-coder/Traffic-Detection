<template>
  <div class="config-panel">
    <div class="panel-header">
      <span class="panel-title">检测参数设置</span>
      <button class="btn-reset" @click="resetAll" title="恢复全部默认值">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="1 4 1 10 7 10"/>
          <path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/>
        </svg>
        重置
      </button>
    </div>
    <div class="param-hint">
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>
      </svg>
      参数将在启动检测时生效，请先完成配置再开始检测
    </div>
    <div class="save-video-option">
      <label class="save-video-label">
        <input type="checkbox" v-model="saveVideo" class="save-video-checkbox" />
        <span class="save-video-text">保存检测视频</span>
      </label>
      <span class="param-tip"
        @mouseenter="showTip($event, '勾选后，检测完成时将自动弹出下载提示，可保存带标注的检测视频')"
        @mouseleave="hideTip">?</span>
    </div>
    <div class="param-sections">
      <div v-for="(section, sectionKey) in paramDefs" :key="sectionKey" class="param-section">
        <div class="section-header" @click="toggleSection(sectionKey)">
          <span class="section-label">{{ section.label }}</span>
          <svg class="section-arrow" :class="{ collapsed: collapsedSections[sectionKey] }" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="6 9 12 15 18 9"/>
          </svg>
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

              <div v-if="param.type === 'select'" class="control-wrap">
                <select v-model="form[paramKey]" class="param-select">
                  <option v-for="opt in param.options" :key="opt.value" :value="opt.value">
                    {{ opt.label }}
                  </option>
                </select>
              </div>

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

const SECTION_ORDER = ['model', 'parking', 'congestion', 'wrong_way', 'intrusion', 'resource']

const collapsedSections = reactive({})
const form = reactive({})
const saveVideo = ref(false)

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
  background: transparent;
  padding: 14px;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.panel-title {
  font-size: 11px;
  font-weight: 600;
  color: #94a3b8;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

.btn-reset {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.06);
  color: #94a3b8;
  border-radius: 8px;
  padding: 4px 12px;
  font-size: 11px;
  cursor: pointer;
  transition: all 0.15s;
}
.btn-reset:hover {
  background: rgba(255,255,255,0.08);
  border-color: rgba(255,255,255,0.12);
  color: #e2e8f0;
}

.param-hint {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 11px;
  color: #fbbf24;
  background: rgba(251, 191, 36, 0.06);
  border: 1px solid rgba(251, 191, 36, 0.12);
  border-radius: 8px;
  padding: 8px 10px;
  margin-bottom: 8px;
  line-height: 1.5;
}
.param-hint svg {
  flex-shrink: 0;
  margin-top: 1px;
  opacity: 0.7;
}

.save-video-option {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 8px;
  padding: 8px 12px;
  background: rgba(255,255,255,0.02);
  border: 1px solid rgba(255,255,255,0.04);
  border-radius: 10px;
}
.save-video-label {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  user-select: none;
}
.save-video-checkbox {
  width: 16px;
  height: 16px;
  accent-color: #3b82f6;
  cursor: pointer;
}
.save-video-text {
  font-size: 12px;
  color: #cbd5e1;
  font-weight: 500;
}

.param-sections {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}

.param-section {
  margin-bottom: 2px;
  border-radius: 8px;
  overflow: hidden;
}

.section-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  cursor: pointer;
  border-radius: 8px;
  transition: background 0.15s;
  user-select: none;
}
.section-header:hover {
  background: rgba(255, 255, 255, 0.03);
}

.section-arrow {
  color: #64748b;
  margin-left: auto;
  transition: transform 0.25s ease;
  flex-shrink: 0;
}
.section-arrow.collapsed {
  transform: rotate(-90deg);
}

.section-label {
  font-size: 12px;
  font-weight: 600;
  color: #cbd5e1;
}

.section-body {
  padding: 4px 12px 12px;
  overflow: hidden;
}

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
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(255,255,255,0.02);
  border: 1px solid rgba(255,255,255,0.03);
  transition: all 0.15s;
}
.param-item:hover {
  background: rgba(255,255,255,0.04);
  border-color: rgba(255,255,255,0.06);
}

.param-label-row {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-bottom: 8px;
}

.param-label {
  font-size: 11px;
  color: #94a3b8;
  font-weight: 500;
}

.param-tip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: rgba(255,255,255,0.08);
  color: #64748b;
  font-size: 9px;
  cursor: help;
  flex-shrink: 0;
  transition: all 0.15s;
}
.param-tip:hover {
  background: rgba(255,255,255,0.14);
  color: #94a3b8;
}

.tip-popup-global {
  position: fixed;
  background: rgba(30, 30, 46, 0.95);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255,255,255,0.08);
  color: #e2e8f0;
  font-size: 11px;
  line-height: 1.5;
  padding: 10px 14px;
  border-radius: 10px;
  white-space: normal;
  width: 220px;
  z-index: 99999;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.4);
  pointer-events: none;
}
.tip-popup-global::after {
  content: '';
  position: absolute;
  top: 100%;
  left: 20px;
  border: 5px solid transparent;
  border-top-color: rgba(30, 30, 46, 0.95);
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
  padding: 7px 28px 7px 12px;
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 8px;
  color: #e2e8f0;
  font-size: 12px;
  outline: none;
  transition: border-color 0.15s;
  cursor: pointer;
  -webkit-appearance: none;
  appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M0 0l5 6 5-6z' fill='%2364748b'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 10px center;
}
.param-select:hover {
  border-color: rgba(255,255,255,0.14);
}
.param-select:focus {
  border-color: rgba(59, 130, 246, 0.4);
}
.param-select option {
  background: #1a1a2e;
  color: #e2e8f0;
}

.param-input {
  width: 100%;
  padding: 7px 12px;
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 8px;
  color: #e2e8f0;
  font-size: 12px;
  outline: none;
  transition: border-color 0.15s;
}
.param-input:focus {
  border-color: rgba(59, 130, 246, 0.4);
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
  background: linear-gradient(90deg, #3b82f6, #818cf8);
  border-radius: 2px;
  pointer-events: none;
  transition: width 0.05s;
}

.param-slider {
  width: 100%;
  -webkit-appearance: none;
  appearance: none;
  height: 4px;
  background: rgba(255,255,255,0.1);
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
  background: #818cf8;
  cursor: pointer;
  transition: transform 0.15s, box-shadow 0.15s;
  box-shadow: 0 2px 8px rgba(129, 140, 248, 0.3);
  position: relative;
  z-index: 2;
}
.param-slider::-webkit-slider-thumb:hover {
  transform: scale(1.2);
  box-shadow: 0 0 0 8px rgba(129, 140, 248, 0.12);
}
.param-slider::-webkit-slider-thumb:active {
  transform: scale(1.1);
}

.slider-value {
  min-width: 44px;
  text-align: center;
  font-size: 12px;
  color: #c7d2fe;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  background: rgba(129, 140, 248, 0.1);
  padding: 2px 8px;
  border-radius: 6px;
}

/* Number input */
.number-wrap {
  display: flex;
  align-items: center;
  gap: 0;
}

.num-btn {
  width: 30px;
  height: 30px;
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.08);
  color: #94a3b8;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s;
  flex-shrink: 0;
}
.num-btn:hover:not(:disabled) {
  background: rgba(255,255,255,0.08);
  border-color: rgba(255,255,255,0.14);
  color: #e2e8f0;
}
.num-btn:active:not(:disabled) {
  background: rgba(255,255,255,0.12);
}
.num-btn:disabled {
  opacity: 0.25;
  cursor: not-allowed;
}
.num-btn:first-child {
  border-radius: 8px 0 0 8px;
}
.num-btn:last-child {
  border-radius: 0 8px 8px 0;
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
