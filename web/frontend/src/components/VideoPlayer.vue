<template>
  <div class="video-player">
    <div class="video-container">
      <img
        v-if="isRunning && streamUrl"
        :src="streamUrl"
        alt="检测画面"
        class="video-stream"
        @error="onStreamError"
      />
      <div v-else class="video-placeholder">
        <div class="placeholder-ring">
          <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="5,3 19,12 5,21"/>
            <rect x="1" y="1" width="22" height="22" rx="3"/>
          </svg>
        </div>
        <p>{{ isRunning ? '连接中...' : '上传或选择视频开始检测' }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  isRunning: Boolean,
})

const streamUrl = ref('')

watch(() => props.isRunning, (val) => {
  if (val) {
    streamUrl.value = '/api/stream/video?' + Date.now()
  } else {
    streamUrl.value = ''
  }
})

function onStreamError(e) {
  console.warn('视频流连接断开，尝试重连...')
  setTimeout(() => {
    if (props.isRunning) {
      streamUrl.value = '/api/stream/video?' + Date.now()
    }
  }, 1000)
}
</script>

<style scoped>
.video-player {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: #04040a;
}

.video-container {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  position: relative;
}

.video-stream {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
}

.video-placeholder {
  text-align: center;
}

.placeholder-ring {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 72px;
  height: 72px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.025);
  border: 1px solid rgba(255, 255, 255, 0.05);
  color: #475569;
  margin-bottom: 20px;
  transition: all 0.3s;
}
.video-placeholder:hover .placeholder-ring {
  color: #64748b;
  border-color: rgba(255,255,255,0.08);
}

.video-placeholder p {
  font-size: 13px;
  color: #475569;
  font-weight: 450;
}
</style>
