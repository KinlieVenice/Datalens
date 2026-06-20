<script setup>
import { computed } from "vue";

const props = defineProps({ narrative: Object });

// summary is an array of paragraphs (older runs may be a single string).
const paragraphs = computed(() => {
  const s = props.narrative.summary;
  if (Array.isArray(s)) return s.filter((p) => p && p.trim());
  if (typeof s === "string") return s.split(/\n\n+/).filter((p) => p.trim());
  return [];
});

const findings = computed(() => props.narrative.key_findings || []);
const risks = computed(() => props.narrative.risks || []);
const recommendations = computed(() => props.narrative.recommendations || []);
</script>

<template>
  <section class="insights">
    <p v-if="narrative.fallback" class="notice">
      AI narrative unavailable — showing the computed summary.
      <span v-if="narrative.fallback_reason"> ({{ narrative.fallback_reason }})</span>
    </p>

    <!-- Lede — a clean, full-width single column. -->
    <div v-if="paragraphs.length" class="lede">
      <p class="section-label">Summary</p>
      <p
        v-for="(para, i) in paragraphs"
        :key="i"
        class="para wrap-anywhere"
      >
        {{ para }}
      </p>
    </div>

    <!-- Key findings — enumerated, hairline-ruled, like a report's findings. -->
    <div v-if="findings.length" class="findings">
      <p class="section-label">Key findings</p>
      <ol class="find-list">
        <li v-for="(f, i) in findings" :key="i">
          <span class="find-n">{{ String(i + 1).padStart(2, "0") }}</span>
          <span class="find-txt wrap-anywhere">{{ f }}</span>
        </li>
      </ol>
    </div>

    <!-- Risks vs. recommendations — two columns, a hairline between, dot markers. -->
    <div
      v-if="risks.length || recommendations.length"
      class="columns"
      :class="{ single: !risks.length || !recommendations.length }"
    >
      <div v-if="risks.length" class="col">
        <p class="section-label"><span class="tick risk" aria-hidden="true" />What to watch</p>
        <ul class="point-list">
          <li v-for="(r, i) in risks" :key="i" class="wrap-anywhere">{{ r }}</li>
        </ul>
      </div>
      <div v-if="recommendations.length" class="col">
        <p class="section-label"><span class="tick rec" aria-hidden="true" />What to do next</p>
        <ul class="point-list rec-list">
          <li v-for="(r, i) in recommendations" :key="i" class="wrap-anywhere">{{ r }}</li>
        </ul>
      </div>
    </div>
  </section>
</template>

<style scoped>
.insights {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 16px;
  box-shadow: var(--shadow);
  padding: clamp(var(--s5), 4vw, 56px);
}

.notice {
  font-size: 0.8rem;
  background: var(--warn-bg);
  color: var(--warn-text);
  border: 1px solid var(--warn-border);
  padding: var(--s2) var(--s3);
  border-radius: var(--radius-sm);
  margin-bottom: var(--s5);
}

/* ── Small tracked label used for each block ── */
.section-label {
  display: flex;
  align-items: center;
  gap: var(--s2);
  font-family: var(--font-mono);
  font-size: 0.7rem;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.14em;
  color: var(--faint);
  margin: 0 0 var(--s4);
}

/* ── Lede / article — full width, single column ── */
.para {
  margin: 0 0 var(--s4);
  color: #3a4757;
  font-size: 1rem;
  line-height: 1.75;
  text-wrap: pretty;
}
.para:last-child {
  margin-bottom: 0;
}

/* ── Key findings ── */
.findings {
  margin-top: var(--s7);
  padding-top: var(--s6);
  border-top: 1px solid var(--border);
}
.find-list {
  list-style: none;
  margin: 0;
  padding: 0;
}
.find-list li {
  display: grid;
  grid-template-columns: 2.4rem 1fr;
  gap: var(--s3);
  align-items: baseline;
  padding: var(--s4) 0;
  border-top: 1px solid var(--border);
}
.find-list li:first-child {
  border-top: 0;
  padding-top: 0;
}
.find-n {
  font-family: var(--font-mono);
  font-size: 0.92rem;
  font-weight: 500;
  color: var(--accent);
  font-variant-numeric: tabular-nums;
}
.find-txt {
  font-size: 1rem;
  line-height: 1.6;
  color: var(--text);
}

/* ── Risks / recommendations ── */
.columns {
  margin-top: var(--s7);
  padding-top: var(--s6);
  border-top: 1px solid var(--border);
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: clamp(var(--s5), 5vw, 56px);
  position: relative;
}
.columns:not(.single)::before {
  content: "";
  position: absolute;
  top: var(--s6);
  bottom: 0;
  left: 50%;
  width: 1px;
  background: var(--border);
}
.columns.single {
  grid-template-columns: 1fr;
}
.tick {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}
.tick.risk {
  background: var(--warn-text);
}
.tick.rec {
  background: var(--accent);
}
.point-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: var(--s3);
}
.point-list li {
  position: relative;
  padding-left: var(--s4);
  font-size: 0.95rem;
  line-height: 1.6;
  color: #3a4757;
}
.point-list li::before {
  content: "";
  position: absolute;
  left: 0;
  top: 0.62em;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--warn-text);
  opacity: 0.55;
}
.rec-list li::before {
  background: var(--accent);
  opacity: 0.65;
}

@media (max-width: 720px) {
  .columns {
    grid-template-columns: 1fr;
    gap: var(--s6);
  }
  .columns:not(.single)::before {
    display: none;
  }
  .para.lead {
    font-size: 1.18rem;
  }
}
</style>
