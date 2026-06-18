<script setup>
// Each chart from the backend is { type, title, option } where `option` is a
// ready-to-render ECharts option object (built by core/engines/chart.py).
defineProps({ charts: Array });
</script>

<template>
  <section v-if="charts && charts.length">
    <h2>Charts</h2>
    <div class="charts">
      <div v-for="(c, i) in charts" :key="i" class="chart-card">
        <h3>{{ c.title }}</h3>
        <p v-if="c.description" class="desc">{{ c.description }}</p>
        <v-chart class="chart" :option="c.option" autoresize />
      </div>
    </div>
  </section>
</template>

<style scoped>
h2 {
  font-size: 1.1rem;
  margin: 1.5rem 0 0.5rem;
}
.charts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 1rem;
}
.chart-card {
  border: 1px solid #e3e3e3;
  border-radius: 12px;
  padding: 1rem;
  background: #fff;
}
.chart-card h3 {
  font-size: 0.9rem;
  margin: 0 0 0.2rem;
  color: #444;
}
.chart-card .desc {
  font-size: 0.78rem;
  color: #777;
  margin: 0 0 0.5rem;
  line-height: 1.4;
}
.chart {
  height: 280px;
}
</style>
