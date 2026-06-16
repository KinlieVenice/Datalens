<script setup>
import { fmtNum, fmtPct } from "../format";

defineProps({ kpis: Object, trend: Object });
</script>

<template>
  <section>
    <h2>Key metrics</h2>
    <p class="records">{{ fmtNum(kpis.total_records) }} records</p>
    <div class="grid">
      <div v-for="(m, col) in kpis.measures" :key="col" class="kpi">
        <div class="kpi-col">{{ col }}</div>
        <div class="kpi-total">{{ fmtNum(m.sum) }}</div>
        <div class="kpi-sub">
          <span>avg {{ fmtNum(m.mean) }}</span>
          <span>median {{ fmtNum(m.median) }}</span>
          <span>max {{ fmtNum(m.max) }}</span>
        </div>
      </div>
    </div>
    <p v-if="trend && trend.available" class="trend">
      Trend ({{ trend.measure_column }}): <strong>{{ trend.direction }}</strong>
      <template
        v-if="trend.growth && trend.growth.available && trend.growth.growth_rate != null"
      >
        · growth {{ fmtPct(trend.growth.growth_rate) }}
      </template>
    </p>
  </section>
</template>

<style scoped>
h2 {
  font-size: 1.1rem;
  margin: 1.5rem 0 0.25rem;
}
.records {
  color: #666;
  margin: 0.1rem 0 0.75rem;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 0.75rem;
}
.kpi {
  padding: 1rem;
  border: 1px solid #e3e3e3;
  border-radius: 12px;
  background: #fff;
}
.kpi-col {
  font-size: 0.8rem;
  color: #777;
}
.kpi-total {
  font-size: 1.5rem;
  font-weight: 700;
  margin: 0.2rem 0;
}
.kpi-sub {
  display: flex;
  gap: 0.6rem;
  flex-wrap: wrap;
  font-size: 0.75rem;
  color: #666;
}
.trend {
  margin-top: 0.75rem;
  color: #444;
}
</style>
