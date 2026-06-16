<script setup>
import { fmtNum, fmtPct } from "../format";

// segments.by_category = { categoryCol: { measureCol: { aggregation, metric_label,
//   breakdown[{value, metric, count, share?}], pareto?, focus? } } }
defineProps({ segments: Object });

// Share / Pareto only make sense for additive (sum) breakdowns.
const hasShare = (seg) => seg.aggregation === "sum";
</script>

<template>
  <section v-if="segments && Object.keys(segments.by_category || {}).length">
    <h2>Breakdowns</h2>
    <div v-for="(measures, cat) in segments.by_category" :key="cat">
      <template v-for="(seg, measure) in measures" :key="measure">
        <h3>
          {{ measure }} by {{ cat }}
          <span v-if="seg.focus" class="focus">goal focus</span>
        </h3>
        <p v-if="seg.pareto" class="pareto">
          Top 3 = {{ fmtPct(seg.pareto.top3_share) }} ·
          {{ seg.pareto.categories_for_80pct }} {{ cat }}(s) make up 80%
        </p>
        <table>
          <thead>
            <tr>
              <th>{{ cat }}</th>
              <th>{{ seg.metric_label }}</th>
              <th v-if="hasShare(seg)">Share</th>
              <th>Count</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in seg.breakdown" :key="row.value">
              <td>{{ row.value }}</td>
              <td>{{ fmtNum(row.metric) }}</td>
              <td v-if="hasShare(seg)">{{ fmtPct(row.share) }}</td>
              <td>{{ row.count }}</td>
            </tr>
          </tbody>
        </table>
      </template>
    </div>
  </section>
</template>

<style scoped>
h2 {
  font-size: 1.1rem;
  margin: 1.5rem 0 0.5rem;
}
h3 {
  font-size: 0.9rem;
  margin: 1rem 0 0.25rem;
  color: #444;
}
.focus {
  font-size: 0.65rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  background: #e7f0ff;
  color: #2456c7;
  padding: 0.1rem 0.45rem;
  border-radius: 999px;
  margin-left: 0.4rem;
}
.pareto {
  font-size: 0.8rem;
  color: #666;
  margin: 0.1rem 0 0.4rem;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
}
th,
td {
  text-align: left;
  padding: 0.4rem 0.5rem;
  border-bottom: 1px solid #eee;
}
th {
  color: #777;
  font-weight: 600;
}
</style>
