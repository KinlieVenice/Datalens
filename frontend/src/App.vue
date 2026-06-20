<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from "vue";
import { analyzeStream } from "./api";
import { fmtNum } from "./format";
import UploadForm from "./components/UploadForm.vue";
import KpiCards from "./components/KpiCards.vue";
import ChartsPanel from "./components/ChartsPanel.vue";
import TablesPanel from "./components/TablesPanel.vue";
import InsightsPanel from "./components/InsightsPanel.vue";
import AnimatedNumber from "./components/AnimatedNumber.vue";

const loading = ref(false);
const stage = ref("");
const error = ref("");
const report = ref(null);
const context = ref(null); // { filename, goal, description, startedAt } of the active run
const composing = ref(false); // slide-over "new analysis" panel open over the report

const STAGE_LABELS = {
  starting: "Uploading",
  loading: "Reading file",
  computing: "Computing metrics",
  classifying: "Understanding columns",
  narrating: "Writing summary",
};
const stageLabel = computed(() => STAGE_LABELS[stage.value] || "Working");

const active = computed(() => loading.value || !!report.value);
const columnCount = computed(() => {
  const t = report.value && report.value.column_types;
  return t ? Object.keys(t).length : null;
});

// Which report sections currently exist — drives the in-page nav.
const sections = computed(() => {
  const r = report.value;
  if (!r) return [];
  const out = [];
  if (r.kpis) out.push({ id: "overview", label: "Overview" });
  if (r.charts && r.charts.length) out.push({ id: "charts", label: "Charts" });
  if (r.tables && r.tables.length) out.push({ id: "tables", label: "Tables" });
  if (r.narrative) out.push({ id: "summary", label: "Summary" });
  return out;
});

function run({ file, description, goal }) {
  loading.value = true;
  composing.value = false; // close the slide-over once a new run starts
  error.value = "";
  stage.value = "starting";
  context.value = {
    filename: file.name,
    goal,
    description,
    startedAt: new Date(),
  };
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
      if (!r) return; // a reset happened mid-stream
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

function reset() {
  report.value = null;
  context.value = null;
  composing.value = false;
  error.value = "";
  loading.value = false;
  stage.value = "";
}

// "New analysis" while a report is open: slide the form over the report rather
// than discarding it — the current report stays put until the new run streams in.
function newAnalysis() {
  if (loading.value) return;
  composing.value = true;
}

function scrollTo(id) {
  document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
}

// ── Scrollspy — highlight the nav item for the section nearest the top ──
const activeSection = ref("");
const visible = new Set();
let observer = null;

function setupObserver() {
  observer?.disconnect();
  visible.clear();
  if (!sections.value.length) {
    activeSection.value = "";
    return;
  }
  observer = new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        if (e.isIntersecting) visible.add(e.target.id);
        else visible.delete(e.target.id);
      }
      const first = sections.value.map((s) => s.id).find((id) => visible.has(id));
      if (first) activeSection.value = first;
    },
    { rootMargin: "-72px 0px -68% 0px", threshold: 0 },
  );
  for (const s of sections.value) {
    const el = document.getElementById(s.id);
    if (el) observer.observe(el);
  }
}

// Re-observe whenever the set of rendered sections changes (streaming in / reset).
watch(
  () => sections.value.map((s) => s.id).join(","),
  async () => {
    await nextTick();
    setupObserver();
  },
);
onBeforeUnmount(() => observer?.disconnect());

function exportPdf() {
  window.print();
}

const generatedAt = computed(() =>
  context.value
    ? context.value.startedAt.toLocaleString(undefined, {
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
      })
    : "",
);
</script>

<template>
  <!-- ░░ LANDING ░░ — editorial split: dark "cover" rail + upload card. -->
  <div v-if="!active" class="landing">
    <div class="land-left">
      <div class="ll-brand">
        <span class="dot" aria-hidden="true" />
        <span class="mark">DATALENS</span>
      </div>

      <div class="ll-mid">
        <p class="ll-kicker">CSV → Report</p>
        <h1 class="ll-headline">
          Your spreadsheet,<br />read like an analyst&nbsp;would.
        </h1>
        <p class="ll-dek">
          DataLens turns a raw CSV into KPIs, charts, breakdowns and a written
          summary. The AI designs the report — Python computes every number.
        </p>

        <ol class="steps">
          <li>
            <span class="step-n">01</span>
            <div><strong>Drop in a CSV</strong><span>Up to 100&nbsp;MB · 500k rows</span></div>
          </li>
          <li>
            <span class="step-n">02</span>
            <div><strong>Name what you’re after</strong><span>A goal, in plain language</span></div>
          </li>
          <li>
            <span class="step-n">03</span>
            <div><strong>Read the report</strong><span>Figures, charts &amp; a summary</span></div>
          </li>
        </ol>
      </div>

      <p class="ll-foot">
        The AI only ever sees a few sample rows — never your full dataset.
      </p>
    </div>

    <div class="land-right">
      <div class="form-wrap">
        <p class="fw-label">Start an analysis</p>
        <UploadForm :loading="loading" @run="run" />
        <p v-if="error" class="land-error">{{ error }}</p>
      </div>
    </div>
  </div>

  <!-- ░░ REPORT ░░ — editorial layout: command bar → masthead → sections. -->
  <div v-else class="report">
    <header class="topbar">
      <div class="tb-left">
        <button class="tb-brand" @click="reset" title="Back to start">
          <span class="dot small" aria-hidden="true" />
          <span class="tb-mark">DATALENS</span>
        </button>
        <span class="tb-sep">/</span>
        <span class="tb-file wrap-anywhere">{{ context.filename }}</span>
      </div>
      <nav v-if="sections.length" class="tb-nav">
        <button
          v-for="s in sections"
          :key="s.id"
          :class="{ active: activeSection === s.id }"
          @click="scrollTo(s.id)"
        >
          {{ s.label }}
        </button>
      </nav>
    </header>

    <!-- Always-visible action dock — bottom-left, can't be missed. -->
    <div class="dock">
      <button
        class="dock-btn primary"
        :disabled="loading"
        @click="newAnalysis"
        title="Start a new analysis"
      >
        <span class="db-ico" aria-hidden="true">＋</span>
        <span class="db-label">New analysis</span>
      </button>
      <button
        v-if="!loading && report && report.kpis"
        class="dock-btn"
        @click="exportPdf"
        title="Print or save this report as PDF"
      >
        <span class="db-ico" aria-hidden="true">⤓</span>
        <span class="db-label">Export PDF</span>
      </button>
    </div>

    <div class="sheet">
      <p v-if="error" class="error">
        <strong>Couldn’t analyze this file.</strong> {{ error }}
      </p>

      <!-- Report cover / masthead -->
      <section class="masthead">
        <div class="mh-body">
          <p class="mh-kicker">
            Analysis report<span v-if="generatedAt"> · {{ generatedAt }}</span>
          </p>
          <h1 class="mh-title wrap-anywhere">{{ context.filename }}</h1>
          <p v-if="context.goal" class="mh-goal wrap-anywhere">{{ context.goal }}</p>
          <div class="mh-stats">
            <div v-if="report && report.kpis" class="stat">
              <span class="stat-n">
                <AnimatedNumber :value="report.kpis.total_records" :format="fmtNum" />
              </span>
              <span class="stat-l">rows</span>
            </div>
            <div v-if="columnCount" class="stat">
              <span class="stat-n">
                <AnimatedNumber :value="columnCount" :format="fmtNum" />
              </span>
              <span class="stat-l">columns</span>
            </div>
            <div v-if="report && report.dataset_type" class="stat">
              <span class="stat-n">{{ report.dataset_type }}</span>
              <span class="stat-l">dataset</span>
            </div>
            <div v-if="report && report.classification_source" class="stat">
              <span class="stat-n">{{ report.classification_source === "ai" ? "AI" : "Rules" }}</span>
              <span class="stat-l">classified</span>
            </div>
          </div>
        </div>
        <p v-if="loading" class="mh-progress">
          <span class="spinner" aria-hidden="true" />{{ stageLabel }}…
        </p>
        <span v-else-if="report && report.cache && report.cache.compute_hit"
              class="mh-cached">cached result</span>
      </section>

      <ul v-if="report && report.notes && report.notes.length" class="notes">
        <li v-for="(n, i) in report.notes" :key="i" class="wrap-anywhere">{{ n }}</li>
      </ul>

      <!-- Overview -->
      <div id="overview" class="block">
        <KpiCards v-if="report && report.kpis" :kpis="report.kpis" :trend="report.trend" />
        <div v-else-if="loading" class="skel-grid">
          <div v-for="n in 4" :key="n" class="skel skel-card" />
        </div>
      </div>

      <!-- Charts -->
      <div v-if="report && report.charts && report.charts.length" id="charts" class="block">
        <ChartsPanel :charts="report.charts" />
      </div>
      <div v-else-if="loading" class="block">
        <p class="eyebrow">Charts</p>
        <div class="skel-stack">
          <div class="skel skel-chart" />
          <div class="skel skel-chart" />
        </div>
      </div>

      <!-- Tables -->
      <div v-if="report && report.tables && report.tables.length" id="tables" class="block">
        <TablesPanel :tables="report.tables" />
      </div>

      <!-- Summary -->
      <div v-if="report && report.narrative" id="summary" class="block">
        <InsightsPanel :narrative="report.narrative" />
      </div>
      <div v-else-if="loading" class="block">
        <p class="eyebrow">Summary</p>
        <div class="skel skel-line" v-for="n in 4" :key="n" />
      </div>
    </div>

    <footer class="report-foot">
      Figures computed locally · the AI only ever saw a few sample rows.
    </footer>

    <!-- Slide-over — start a new analysis without losing the current report. -->
    <transition name="drawer">
      <div v-if="composing" class="drawer-scrim" @click.self="composing = false">
        <aside class="drawer" role="dialog" aria-label="New analysis">
          <div class="drawer-head">
            <p class="fw-label">New analysis</p>
            <button class="drawer-x" @click="composing = false" aria-label="Close">✕</button>
          </div>
          <p class="drawer-note">Your current report stays open until this one is ready.</p>
          <UploadForm :loading="loading" @run="run" />
          <p v-if="error" class="land-error">{{ error }}</p>
        </aside>
      </div>
    </transition>
  </div>
</template>

<style scoped>
/* ════ LANDING — editorial split ════ */
.landing {
  min-height: 100vh;
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
}
.dot {
  width: 11px;
  height: 11px;
  border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 0 4px rgba(13, 148, 136, 0.18);
  flex-shrink: 0;
}
.dot.small {
  width: 9px;
  height: 9px;
  box-shadow: 0 0 0 3px rgba(13, 148, 136, 0.18);
}
.mark {
  font-family: var(--font-mono);
  font-weight: 600;
  letter-spacing: 0.22em;
  font-size: 0.95rem;
}

/* Left rail — same "cover" language as the report masthead. */
.land-left {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: var(--s6);
  padding: var(--s7) clamp(var(--s5), 5vw, 64px);
  color: #e6ebf2;
  overflow: hidden;
  background:
    radial-gradient(120% 120% at 0% 0%, #14352f 0%, rgba(20, 53, 47, 0) 55%),
    linear-gradient(160deg, #0e1726 0%, #0a0f1a 100%);
}
.land-left::before {
  content: "";
  position: absolute;
  inset: 0;
  background-image: linear-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
  background-size: 34px 34px;
  mask-image: radial-gradient(80% 70% at 0% 0%, #000 0%, transparent 70%);
  pointer-events: none;
}
.ll-brand,
.ll-mid,
.ll-foot {
  position: relative;
}
.ll-brand {
  display: flex;
  align-items: center;
  gap: var(--s2);
}
.ll-brand .mark {
  color: #fff;
}
.ll-kicker {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.16em;
  color: #5eead4;
  margin: 0 0 var(--s4);
}
.ll-headline {
  font-size: clamp(2rem, 3.4vw, 2.75rem);
  line-height: 1.07;
  letter-spacing: -0.025em;
  color: #fff;
  margin: 0;
}
.ll-dek {
  font-size: 1rem;
  line-height: 1.6;
  color: #9fb0c2;
  max-width: 42ch;
  margin: var(--s4) 0 0;
}
.steps {
  list-style: none;
  margin: var(--s6) 0 0;
  padding: 0;
  display: grid;
  gap: var(--s4);
}
.steps li {
  display: flex;
  align-items: baseline;
  gap: var(--s4);
}
.step-n {
  font-family: var(--font-mono);
  font-size: 0.82rem;
  color: #5eead4;
  padding-top: 2px;
  flex-shrink: 0;
}
.steps strong {
  display: block;
  font-weight: 600;
  color: #e6ebf2;
  font-size: 0.96rem;
}
.steps span {
  font-size: 0.82rem;
  color: #6b7a8d;
}
.ll-foot {
  font-size: 0.78rem;
  line-height: 1.55;
  color: #6b7a8d;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  padding-top: var(--s4);
}

/* Right — the upload card, vertically centered. */
.land-right {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: var(--s6) clamp(var(--s4), 5vw, 64px);
  background: var(--bg);
}
.form-wrap {
  width: 100%;
  max-width: 440px;
}
.fw-label {
  font-size: 0.74rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: var(--faint);
  margin: 0 0 var(--s4);
}
.land-error {
  margin: var(--s4) 0 0;
  color: var(--danger);
  background: var(--danger-bg);
  border: 1px solid var(--danger-line);
  padding: var(--s2) var(--s4);
  border-radius: var(--radius-sm);
  font-size: 0.86rem;
}

/* ════ REPORT ════ */
.report {
  min-height: 100vh;
  padding-bottom: 96px; /* clear the fixed action dock */
}
.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  gap: var(--s4);
  padding: var(--s3) var(--s5);
  background: rgba(255, 255, 255, 0.82);
  backdrop-filter: saturate(140%) blur(10px);
  border-bottom: 1px solid var(--border);
}
.tb-left {
  display: flex;
  align-items: center;
  gap: var(--s2);
  min-width: 0;
  flex: 1;
}
.tb-brand {
  display: inline-flex;
  align-items: center;
  gap: var(--s2);
  border: 0;
  background: transparent;
  padding: 4px 6px;
  margin: -4px -2px;
  border-radius: 7px;
  cursor: pointer;
  transition: background 0.12s;
}
.tb-brand:hover {
  background: var(--accent-weak);
}
.tb-mark {
  font-family: var(--font-mono);
  font-weight: 600;
  letter-spacing: 0.16em;
  font-size: 0.78rem;
  color: var(--text);
}
.tb-sep {
  color: var(--border-strong);
}
.tb-file {
  font-size: 0.85rem;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.tb-nav {
  display: flex;
  gap: 2px;
  flex-shrink: 0;
}
.tb-nav button {
  border: 0;
  background: transparent;
  color: var(--muted);
  font: inherit;
  font-size: 0.82rem;
  padding: 5px 11px;
  border-radius: 999px;
  cursor: pointer;
}
.tb-nav button:hover {
  background: var(--accent-weak);
  color: var(--accent-ink);
}
.tb-nav button.active {
  background: var(--accent-weak);
  color: var(--accent-ink);
  font-weight: 600;
}

/* Fixed action dock — bottom-left, always reachable. */
.dock {
  position: fixed;
  left: var(--s5);
  bottom: var(--s5);
  z-index: 40;
  display: flex;
  gap: var(--s2);
}
.dock-btn {
  display: inline-flex;
  align-items: center;
  gap: var(--s2);
  font: inherit;
  font-size: 0.86rem;
  font-weight: 600;
  padding: 10px 16px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--panel);
  color: var(--text);
  cursor: pointer;
  box-shadow: var(--shadow-hover);
  transition: transform 0.1s, background 0.12s, border-color 0.12s, color 0.12s;
}
.dock-btn:hover {
  transform: translateY(-1px);
  border-color: var(--accent);
  color: var(--accent-ink);
}
.dock-btn.primary {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}
.dock-btn.primary:hover {
  background: var(--accent-ink);
  border-color: var(--accent-ink);
  color: #fff;
}
.db-ico {
  font-size: 1rem;
  line-height: 1;
}

.sheet {
  max-width: var(--content-max);
  margin: 0 auto;
  padding: var(--s6) var(--s5) var(--s5);
}

/* Report cover */
.masthead {
  position: relative;
  border-radius: 16px;
  padding: var(--s6);
  background:
    radial-gradient(120% 140% at 100% 0%, #14352f 0%, rgba(20, 53, 47, 0) 55%),
    linear-gradient(160deg, #0e1726 0%, #0a0f1a 100%);
  color: #e6ebf2;
  overflow: hidden;
  margin-bottom: var(--s6);
}
.masthead::before {
  content: "";
  position: absolute;
  inset: 0;
  background-image: linear-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
  background-size: 32px 32px;
  mask-image: radial-gradient(70% 90% at 80% 0%, #000 0%, transparent 70%);
  pointer-events: none;
}
.mh-body {
  position: relative;
}
.mh-kicker {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #5eead4;
  margin: 0 0 var(--s3);
}
.mh-title {
  font-size: 2rem;
  line-height: 1.12;
  letter-spacing: -0.02em;
  color: #fff;
  margin: 0;
}
.mh-goal {
  font-size: 1rem;
  color: #9fb0c2;
  margin: var(--s3) 0 0;
  max-width: 60ch;
}
.mh-stats {
  display: flex;
  flex-wrap: wrap;
  gap: var(--s6);
  margin-top: var(--s5);
  padding-top: var(--s5);
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}
.stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.stat-n {
  font-size: 1.35rem;
  font-weight: 600;
  color: #fff;
  text-transform: capitalize;
}
.stat-l {
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: #6b7a8d;
}
.mh-progress {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: var(--s2);
  margin: var(--s5) 0 0;
  font-size: 0.85rem;
  color: #9fb0c2;
}
.mh-cached {
  position: absolute;
  top: var(--s5);
  right: var(--s6);
  font-family: var(--font-mono);
  font-size: 0.68rem;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(94, 234, 212, 0.12);
  color: #5eead4;
  border: 1px solid rgba(94, 234, 212, 0.25);
}
.spinner {
  width: 13px;
  height: 13px;
  border: 2px solid rgba(255, 255, 255, 0.25);
  border-top-color: #5eead4;
  border-radius: 50%;
  display: inline-block;
  animation: spin 0.7s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.error {
  color: var(--danger);
  background: var(--danger-bg);
  border: 1px solid var(--danger-line);
  padding: var(--s3) var(--s4);
  border-radius: var(--radius-sm);
  font-size: 0.9rem;
  margin: 0 0 var(--s5);
}
.notes {
  list-style: none;
  margin: 0 0 var(--s6);
  padding: var(--s3) var(--s4);
  background: var(--warn-bg);
  border: 1px solid var(--warn-border);
  border-radius: var(--radius-sm);
  display: grid;
  gap: var(--s1);
}
.notes li {
  font-size: 0.83rem;
  color: var(--warn-text);
  line-height: 1.5;
}

.block {
  scroll-margin-top: 72px;
}
.block + .block {
  margin-top: var(--s6);
}

/* Skeletons */
.skel {
  background: linear-gradient(100deg, #eef1f4 30%, #f6f8fa 50%, #eef1f4 70%);
  background-size: 200% 100%;
  animation: shimmer 1.3s ease-in-out infinite;
  border-radius: var(--radius);
}
@keyframes shimmer {
  to {
    background-position: -200% 0;
  }
}
.skel-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: var(--s3);
}
.skel-stack {
  display: grid;
  grid-template-columns: 1fr;
  gap: var(--s4);
}
.skel-card {
  height: 116px;
}
.skel-chart {
  height: 340px;
}
.skel-line {
  height: 14px;
  margin-bottom: var(--s3);
}
.skel-line:nth-child(odd) {
  width: 92%;
}
.skel-line:last-child {
  width: 64%;
}

.report-foot {
  max-width: var(--content-max);
  margin: 0 auto;
  padding: var(--s6) var(--s5);
  font-size: 0.78rem;
  color: var(--faint);
  text-align: center;
  border-top: 1px solid var(--border);
}

/* ── Slide-over "new analysis" panel ── */
.drawer-scrim {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: flex;
  justify-content: flex-end;
  background: rgba(11, 18, 32, 0.42);
  backdrop-filter: blur(2px);
}
.drawer {
  width: min(460px, 100%);
  height: 100%;
  overflow-y: auto;
  background: var(--bg);
  border-left: 1px solid var(--border);
  box-shadow: -16px 0 40px rgba(15, 24, 37, 0.18);
  padding: var(--s5);
}
.drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--s2);
}
.drawer-head .fw-label {
  margin: 0;
}
.drawer-x {
  border: 0;
  background: transparent;
  color: var(--faint);
  font-size: 0.9rem;
  cursor: pointer;
  padding: 6px;
  border-radius: 6px;
  line-height: 1;
}
.drawer-x:hover {
  color: var(--text);
  background: var(--panel-2);
}
.drawer-note {
  font-size: 0.82rem;
  color: var(--muted);
  margin: 0 0 var(--s4);
}

/* enter/leave: scrim fades, panel slides in from the right */
.drawer-enter-active,
.drawer-leave-active {
  transition: opacity 0.2s ease;
}
.drawer-enter-active .drawer,
.drawer-leave-active .drawer {
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}
.drawer-enter-from,
.drawer-leave-to {
  opacity: 0;
}
.drawer-enter-from .drawer,
.drawer-leave-to .drawer {
  transform: translateX(100%);
}
@media (prefers-reduced-motion: reduce) {
  .drawer-enter-active .drawer,
  .drawer-leave-active .drawer {
    transition: none;
  }
}

@media (max-width: 880px) {
  .landing {
    grid-template-columns: 1fr;
  }
  .land-left {
    padding: var(--s6) var(--s5);
    gap: var(--s5);
  }
  .steps {
    margin-top: var(--s5);
  }
}
@media (max-width: 720px) {
  .tb-nav {
    display: none;
  }
  .sheet {
    padding: var(--s5) var(--s4);
  }
  .masthead {
    padding: var(--s5);
  }
  .mh-title {
    font-size: 1.5rem;
  }
  .dock {
    left: var(--s4);
    right: var(--s4);
    bottom: var(--s4);
  }
  .dock-btn {
    flex: 1;
    justify-content: center;
  }
}

/* ── Print / save-as-PDF — turn the report into a clean document ── */
@media print {
  .topbar,
  .report-foot,
  .dock {
    display: none !important;
  }
  .sheet {
    max-width: none;
    padding: 0;
  }
  .masthead {
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
    border-radius: 12px;
  }
  .block {
    break-inside: avoid;
    margin-top: var(--s5) !important;
  }
}
</style>
