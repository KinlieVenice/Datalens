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
</script>

<template>
  <section>
    <h2>Insights</h2>
    <p v-if="narrative.fallback" class="notice">
      AI narrative unavailable — showing the computed summary.
      <span v-if="narrative.fallback_reason"> ({{ narrative.fallback_reason }})</span>
    </p>
    <p v-for="(para, i) in paragraphs" :key="i" class="summary">{{ para }}</p>

    <template v-if="narrative.key_findings && narrative.key_findings.length">
      <h3>Key findings</h3>
      <ul>
        <li v-for="(f, i) in narrative.key_findings" :key="i">{{ f }}</li>
      </ul>
    </template>
    <template v-if="narrative.risks && narrative.risks.length">
      <h3>Risks</h3>
      <ul>
        <li v-for="(r, i) in narrative.risks" :key="i">{{ r }}</li>
      </ul>
    </template>
    <template
      v-if="narrative.recommendations && narrative.recommendations.length"
    >
      <h3>Recommendations</h3>
      <ul>
        <li v-for="(r, i) in narrative.recommendations" :key="i">{{ r }}</li>
      </ul>
    </template>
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
.notice {
  font-size: 0.8rem;
  background: #fff3e0;
  color: #8a5a00;
  padding: 0.5rem 0.75rem;
  border-radius: 8px;
}
.summary {
  line-height: 1.5;
  color: #222;
}
ul {
  margin: 0.25rem 0;
  padding-left: 1.2rem;
}
li {
  margin: 0.2rem 0;
  line-height: 1.4;
}
</style>
