<script setup>
import { ref } from "vue";
import { analyzeStream } from "./api";
import UploadForm from "./components/UploadForm.vue";
import KpiCards from "./components/KpiCards.vue";
import ChartsPanel from "./components/ChartsPanel.vue";
import TablesPanel from "./components/TablesPanel.vue";
import InsightsPanel from "./components/InsightsPanel.vue";

const loading = ref(false);
const stage = ref("");
const error = ref("");
const report = ref(null);

function run({ file, description, goal }) {
  loading.value = true;
  error.value = "";
  stage.value = "starting";
  // Start with an empty shell so panels can fill in as events arrive.
  report.value = {
    kpis: null,
    trend: null,
    charts: [],
    tables: [],
    narrative: null,
    notes: [],
    cache: null,
  };

  analyzeStream(file, description, goal, {
    onEvent(type, data) {
      const r = report.value;
      if (type === "status") stage.value = data.stage || "";
      else if (type === "notes") r.notes = data;
      else if (type === "meta") Object.assign(r, data);
      else if (type === "kpis") r.kpis = data;
      else if (type === "trend") r.trend = data;
      else if (type === "anomalies") r.anomalies = data;
      else if (type === "tables") r.tables = data;
      else if (type === "charts") r.charts = data;
      else if (type === "narrative") r.narrative = data;
      else if (type === "done") {
        r.cache = data.cache;
        loading.value = false;
        stage.value = "";
      }
    },
    onError(message) {
      error.value = message;
      loading.value = false;
      stage.value = "";
    },
  });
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
    <p v-if="loading" class="loading">
      Analyzing…<template v-if="stage"> ({{ stage }})</template>
    </p>

    <div v-if="report" class="report">
      <div v-if="report.dataset_type" class="meta">
        <span class="pill">{{ report.dataset_type }}</span>
        <span class="pill" :class="report.classification_source">
          classified: {{ report.classification_source }}
        </span>
        <span v-if="report.cache && report.cache.compute_hit" class="pill cache">
          cache hit
        </span>
      </div>

      <ul v-if="report.notes && report.notes.length" class="notes">
        <li v-for="(n, i) in report.notes" :key="i">ℹ️ {{ n }}</li>
      </ul>

      <KpiCards v-if="report.kpis" :kpis="report.kpis" :trend="report.trend" />
      <ChartsPanel :charts="report.charts" />
      <TablesPanel :tables="report.tables" />

      <InsightsPanel v-if="report.narrative" :narrative="report.narrative" />
      <p v-else-if="loading" class="pending">Generating the written summary…</p>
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
.pending {
  color: #888;
  font-style: italic;
}
.notes {
  list-style: none;
  margin: 0 0 1rem;
  padding: 0.6rem 0.9rem;
  background: #fff8e1;
  border: 1px solid #ffe0a3;
  border-radius: 8px;
}
.notes li {
  font-size: 0.85rem;
  color: #7a5a00;
  line-height: 1.4;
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
