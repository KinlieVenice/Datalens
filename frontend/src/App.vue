<script setup>
import { ref } from "vue";
import { analyze } from "./api";
import UploadForm from "./components/UploadForm.vue";
import KpiCards from "./components/KpiCards.vue";
import ChartsPanel from "./components/ChartsPanel.vue";
import SegmentsPanel from "./components/SegmentsPanel.vue";
import InsightsPanel from "./components/InsightsPanel.vue";

const loading = ref(false);
const error = ref("");
const report = ref(null);

async function run({ file, description, goal }) {
  loading.value = true;
  error.value = "";
  report.value = null;
  try {
    report.value = await analyze(file, description, goal);
  } catch (e) {
    error.value = e.message;
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="page">
    <header>
      <h1>DataLens</h1>
      <p class="tag">
        Upload a spreadsheet → KPIs, charts, and an AI summary. Your numbers are
        computed locally; the AI only ever sees a few sample rows.
      </p>
    </header>

    <UploadForm :loading="loading" @run="run" />

    <p v-if="error" class="error">⚠️ {{ error }}</p>
    <p v-if="loading" class="loading">Analyzing…</p>

    <div v-if="report" class="report">
      <div class="meta">
        <span class="pill">{{ report.dataset_type }}</span>
        <span class="pill" :class="report.classification_source">
          classified: {{ report.classification_source }}
        </span>
        <span v-if="report.cache && report.cache.compute_hit" class="pill cache">
          cache hit
        </span>
      </div>
      <KpiCards :kpis="report.kpis" :trend="report.trend" />
      <ChartsPanel :charts="report.charts" />
      <SegmentsPanel :segments="report.segments" />
      <InsightsPanel :narrative="report.narrative" />
    </div>
  </div>
</template>

<style scoped>
.page {
  max-width: 1000px;
  margin: 0 auto;
  padding: 2rem 1.5rem;
}
header h1 {
  margin: 0;
  font-size: 1.8rem;
}
.tag {
  color: #555;
  margin: 0.25rem 0 1.5rem;
  line-height: 1.4;
}
.error {
  color: #b00020;
  background: #fdecef;
  padding: 0.75rem 1rem;
  border-radius: 8px;
}
.loading {
  color: #555;
}
.meta {
  display: flex;
  gap: 0.5rem;
  margin: 1.25rem 0;
  flex-wrap: wrap;
}
.pill {
  font-size: 0.72rem;
  padding: 0.2rem 0.6rem;
  border-radius: 999px;
  background: #eef;
  color: #225;
}
.pill.ai {
  background: #e7f6e7;
  color: #166016;
}
.pill.heuristic {
  background: #fff3e0;
  color: #8a5a00;
}
.pill.cache {
  background: #eee;
  color: #555;
}
</style>
