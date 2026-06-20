<script setup>
// Each chart from the backend is { type, title, option } where `option` is a
// ready-to-render ECharts option object (built by core/engines/chart.py).
defineProps({ charts: Array });
</script>

<template>
  <section v-if="charts && charts.length">
    <p class="eyebrow">Charts</p>
    <div class="charts">
      <div v-for="(c, i) in charts" :key="i" class="chart-card">
        <h3 class="wrap-anywhere">{{ c.title }}</h3>
        <p v-if="c.description" class="desc wrap-anywhere">{{ c.description }}</p>
        <v-chart class="chart" :option="c.option" autoresize />
      </div>
    </div>
  </section>
</template>

<style scoped>
.charts {
  display: grid;
  grid-template-columns: 1fr; /* one chart per row — never cramped */
  gap: var(--s4);
}
.chart-card {
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: var(--s4) var(--s5);
  background: var(--panel);
  box-shadow: var(--shadow);
  transition: box-shadow 0.15s, transform 0.15s;
  min-width: 0;
}
.chart-card:hover {
  box-shadow: var(--shadow-hover);
  transform: translateY(-1px);
}
.chart-card h3 {
  font-size: 0.95rem;
  font-weight: 600;
  margin: 0 0 var(--s1);
  color: var(--text);
}
.chart-card .desc {
  font-size: 0.79rem;
  color: var(--muted);
  margin: 0 0 var(--s3);
  line-height: 1.5;
}
.chart {
  height: 380px;
}
</style>
