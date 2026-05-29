<template>
  <div class="chart-panel">
    <div class="panel-header">
      <span class="panel-title">统计图表</span>
    </div>
    <div class="charts-container">
      <div class="chart-wrapper">
        <VChart :option="fpsOption" autoresize class="chart" />
      </div>
      <div class="chart-wrapper">
        <VChart :option="cpuOption" autoresize class="chart" />
      </div>
      <div class="chart-wrapper">
        <VChart :option="trackOption" autoresize class="chart" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, TitleComponent } from 'echarts/components'

use([CanvasRenderer, LineChart, GridComponent, TooltipComponent, TitleComponent])

const props = defineProps({
  chartData: Object,
})

const grid = { top: 22, right: 14, bottom: 18, left: 44 }

function makeLineOption(data, color, name, unit = '') {
  const unitLabel = unit ? ` (${unit})` : ''
  return {
    animation: false,
    grid,
    title: {
      text: name + unitLabel,
      left: 4,
      top: 2,
      textStyle: {
        color: '#94a3b8',
        fontSize: 10,
        fontWeight: 500,
      },
    },
    tooltip: {
      trigger: 'axis',
      textStyle: { fontSize: 11 },
      backgroundColor: 'rgba(22,22,36,0.9)',
      borderColor: 'rgba(255,255,255,0.08)',
      formatter: (p) => `${name}: ${p[0]?.value?.toFixed(1)}${unit}`,
    },
    xAxis: { type: 'category', show: false },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: 'rgba(255,255,255,0.05)' } },
      axisLabel: {
        color: '#64748b',
        fontSize: 10,
        margin: 8,
      },
      splitNumber: 3,
      minInterval: 1,
    },
    series: [{
      type: 'line',
      data: data,
      smooth: true,
      symbol: 'none',
      lineStyle: { color, width: 1.5 },
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: hexToRgba(color, 0.18) },
            { offset: 1, color: 'transparent' },
          ],
        },
      },
      name,
    }],
  }
}

function hexToRgba(hex, alpha) {
  const r = parseInt(hex.slice(1, 3), 16)
  const g = parseInt(hex.slice(3, 5), 16)
  const b = parseInt(hex.slice(5, 7), 16)
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

const fpsOption = computed(() => makeLineOption(
  props.chartData?.fps_history || [], '#818cf8', 'FPS', '帧/秒'
))

const cpuOption = computed(() => makeLineOption(
  props.chartData?.cpu_history || [], '#fb923c', 'CPU 占用', '%'
))

const trackOption = computed(() => makeLineOption(
  props.chartData?.track_history || [], '#34d399', '跟踪车辆数', '辆'
))
</script>

<style scoped>
.chart-panel {
  background: rgba(255, 255, 255, 0.025);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 14px;
  padding: 16px;
  flex-shrink: 0;
}

.panel-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.panel-title {
  font-size: 11px;
  font-weight: 600;
  color: #94a3b8;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}

.charts-container {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.chart-wrapper {
  height: 90px;
}

.chart {
  width: 100%;
  height: 100%;
}
</style>
