<script setup>
import { fmtNum, fmtPct } from "../format";
import AnimatedNumber from "./AnimatedNumber.vue";

defineProps({ kpis: Object, trend: Object });

// Lead each card with the meaningful statistic for that measure: a total for
// additive amounts, but the average/median for rates, ages, scores, etc. — the
// backend tells us which via `preferred`. Falls back to sum for older payloads.
const HEADLINE = {
  sum: { key: "sum", label: "total" },
  average: { key: "mean", label: "average" },
  median: { key: "median", label: "median" },
};
function headline(m) {
  return HEADLINE[m.preferred] || HEADLINE.sum;
}
</script>

<template>
  <section>
    <p class="eyebrow">Key metrics</p>
    <div class="grid">
      <div v-for="(m, col) in kpis.measures" :key="col" class="kpi">
        <div class="kpi-col wrap-anywhere" :title="col">{{ col }}</div>
        <div class="kpi-total">
          <AnimatedNumber :value="m[headline(m).key]" :format="fmtNum" />
        </div>
        <div class="kpi-stat-label">{{ headline(m).label }}</div>
        <div class="kpi-sub">
          <span v-if="headline(m).key !== 'sum'">total <span class="num">{{ fmtNum(m.sum) }}</span></span>
          <span v-if="headline(m).key !== 'mean'">avg <span class="num">{{ fmtNum(m.mean) }}</span></span>
          <span v-if="headline(m).key !== 'median'">median <span class="num">{{ fmtNum(m.median) }}</span></span>
          <span>max <span class="num">{{ fmtNum(m.max) }}</span></span>
        </div>
      </div>
    </div>
    <p v-if="trend && trend.available" class="trend">
      Trend ({{ trend.measure_column }}): <strong>{{ trend.direction }}</strong>
      <template
        v-if="trend.growth && trend.growth.available && trend.growth.growth_rate != null"
      >
        · growth <span class="num">{{ fmtPct(trend.growth.growth_rate) }}</span>
      </template>
    </p>
  </section>
</template>

<style scoped>
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: var(--s3);
}
.kpi {
  padding: var(--s4) var(--s4) var(--s4) calc(var(--s4) - 3px);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: var(--radius);
  background: var(--panel);
  box-shadow: var(--shadow);
  min-width: 0;
}
.kpi-col {
  font-size: 0.78rem;
  color: var(--muted);
  font-weight: 500;
}
.kpi-total {
  font-size: 1.7rem;
  font-weight: 600;
  margin: var(--s2) 0 2px;
  color: var(--text);
  line-height: 1.1;
  overflow-wrap: anywhere;
}
.kpi-stat-label {
  font-family: var(--font-mono);
  font-size: 0.64rem;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--accent-ink);
  margin-bottom: var(--s2);
}
.kpi-sub {
  display: flex;
  gap: var(--s3);
  flex-wrap: wrap;
  font-size: 0.72rem;
  color: var(--faint);
}
.kpi-sub .num {
  color: var(--muted);
}
.trend {
  margin: var(--s4) 0 0;
  font-size: 0.85rem;
  color: var(--muted);
}
.trend strong {
  color: var(--accent-ink);
  font-weight: 600;
  text-transform: capitalize;
}
</style>
