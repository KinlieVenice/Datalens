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
  <section>
    <p class="eyebrow">Summary</p>
    <p v-if="narrative.fallback" class="notice">
      AI narrative unavailable — showing the computed summary.
      <span v-if="narrative.fallback_reason"> ({{ narrative.fallback_reason }})</span>
    </p>

    <!-- Lead prose — first paragraph carries the headline read. -->
    <div class="prose">
      <p
        v-for="(para, i) in paragraphs"
        :key="i"
        class="summary wrap-anywhere"
        :class="{ lead: i === 0 }"
      >
        {{ para }}
      </p>
    </div>

    <!-- Key findings — numbered, the evidence the rest leans on. -->
    <div v-if="findings.length" class="findings">
      <h3 class="grp-title">Key findings</h3>
      <ol class="find-list">
        <li v-for="(f, i) in findings" :key="i" class="wrap-anywhere">
          <span class="find-n num">{{ String(i + 1).padStart(2, "0") }}</span>
          <span class="find-txt">{{ f }}</span>
        </li>
      </ol>
    </div>

    <!-- Risks vs. recommendations — distinct meanings, distinct treatments. -->
    <div
      v-if="risks.length || recommendations.length"
      class="split"
      :class="{ single: !risks.length || !recommendations.length }"
    >
      <div v-if="risks.length" class="ins-card risk">
        <h3 class="grp-title">
          <span class="grp-ico" aria-hidden="true">!</span>Risks
        </h3>
        <ul class="ins-list">
          <li v-for="(r, i) in risks" :key="i" class="wrap-anywhere">{{ r }}</li>
        </ul>
      </div>
      <div v-if="recommendations.length" class="ins-card rec">
        <h3 class="grp-title">
          <span class="grp-ico" aria-hidden="true">→</span>Recommendations
        </h3>
        <ul class="ins-list">
          <li v-for="(r, i) in recommendations" :key="i" class="wrap-anywhere">{{ r }}</li>
        </ul>
      </div>
    </div>
  </section>
</template>

<style scoped>
section {
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--panel);
  box-shadow: var(--shadow);
  padding: var(--s5) var(--s6);
}

.notice {
  font-size: 0.8rem;
  background: var(--warn-bg);
  color: var(--warn-text);
  border: 1px solid var(--warn-border);
  padding: var(--s2) var(--s3);
  border-radius: var(--radius-sm);
  margin-bottom: var(--s4);
}

/* ── Lead prose ── */
.summary {
  line-height: 1.7;
  color: #2b3645;
  font-size: 0.95rem;
  margin: 0 0 var(--s4);
}
.summary:last-child {
  margin-bottom: 0;
}
.summary.lead {
  font-size: 1.08rem;
  line-height: 1.6;
  color: var(--text);
}

/* ── Key findings ── */
.findings {
  margin-top: var(--s6);
  padding-top: var(--s5);
  border-top: 1px solid var(--border);
}
.grp-title {
  font-size: 0.74rem;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  font-weight: 600;
  color: var(--muted);
  margin: 0 0 var(--s4);
  display: flex;
  align-items: center;
  gap: var(--s2);
}
.find-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: var(--s3);
}
.find-list li {
  display: flex;
  gap: var(--s3);
  align-items: baseline;
  font-size: 0.95rem;
  line-height: 1.55;
  color: #2b3645;
}
.find-n {
  flex-shrink: 0;
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--accent-ink);
}
.find-txt {
  min-width: 0;
}

/* ── Risks / recommendations split ── */
.split {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--s4);
  margin-top: var(--s5);
}
.split.single {
  grid-template-columns: 1fr;
}
.ins-card {
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: var(--s4) var(--s5);
}
.ins-card.risk {
  background: var(--warn-bg);
  border-color: var(--warn-border);
}
.ins-card.risk .grp-title {
  color: var(--warn-text);
}
.ins-card.rec {
  background: var(--accent-weak);
  border-color: var(--accent-line);
}
.ins-card.rec .grp-title {
  color: var(--accent-ink);
}
.grp-ico {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  font-size: 0.72rem;
  font-weight: 700;
  line-height: 1;
}
.ins-card.risk .grp-ico {
  background: var(--warn-border);
  color: var(--warn-text);
}
.ins-card.rec .grp-ico {
  background: var(--accent-line);
  color: var(--accent-ink);
}
.ins-list {
  margin: 0;
  padding-left: var(--s4);
  display: grid;
  gap: var(--s2);
}
.ins-list li {
  line-height: 1.55;
  font-size: 0.9rem;
  color: #3a4757;
}

@media (max-width: 720px) {
  section {
    padding: var(--s5) var(--s4);
  }
  .split {
    grid-template-columns: 1fr;
  }
}
</style>
