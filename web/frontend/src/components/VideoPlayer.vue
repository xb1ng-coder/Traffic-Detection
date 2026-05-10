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
        <div class="placeholder-icon">🎥</div>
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
  background: #000;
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
  color: #5a6a7a;
}

.placeholder-icon {
  font-size: 64px;
  margin-bottom: 12px;
}

.video-placeholder p {
  font-size: 14px;
}
</style>
