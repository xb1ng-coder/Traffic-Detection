<template>
  <div class="chart-panel">
    <h3 class="panel-title">统计图表</h3>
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
import { GridComponent, TooltipComponent } from 'echarts/components'

use([CanvasRenderer, LineChart, GridComponent, TooltipComponent])

const props = defineProps({
  chartData: Object,
})

const baseChartConfig = {
  animation: false,
  grid: { top: 20, right: 10, bottom: 20, left: 40 },
  tooltip: { trigger: 'axis', textStyle: { fontSize: 11 } },
  xAxis: { type: 'category', show: false },
  yAxis: { type: 'value', splitLine: { lineStyle: { color: '#1a2a3a' } }, axisLabel: { color: '#7a8a9a', fontSize: 10 } },
}

function makeLineOption(data, color, name, unit = '') {
  return {
    ...baseChartConfig,
    series: [{
      type: 'line',
      data: data,
      smooth: true,
      symbol: 'none',
      lineStyle: { color, width: 2 },
      areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [
        { offset: 0, color: color.replace(')', ', 0.3)').replace('rgb', 'rgba') },
        { offset: 1, color: 'transparent' },
      ]}},
      name,
    }],
    tooltip: { ...baseChartConfig.tooltip, formatter: (p) => `${name}: ${p[0]?.value?.toFixed(1)}${unit}` },
  }
}

const fpsOption = computed(() => makeLineOption(
  props.chartData?.fps_history || [], 'rgb(79, 195, 247)', 'FPS'
))

const cpuOption = computed(() => makeLineOption(
  props.chartData?.cpu_history || [], 'rgb(255, 152, 0)', 'CPU', '%'
))

const trackOption = computed(() => makeLineOption(
  props.chartData?.track_history || [], 'rgb(105, 240, 174)', '车辆数'
))
</script>

<style scoped>
.chart-panel {
  background: #1a2a3a;
  border: 1px solid #2a3a4a;
  border-radius: 8px;
  padding: 12px;
  flex-shrink: 0;
}

.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #4fc3f7;
  margin-bottom: 8px;
  padding-bottom: 6px;
  border-bottom: 1px solid #2a3a4a;
}

.charts-container {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.chart-wrapper {
  height: 80px;
}

.chart {
  width: 100%;
  height: 100%;
}
</style>
