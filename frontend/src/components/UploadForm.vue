<script setup>
import { ref, computed } from "vue";

defineProps({ loading: Boolean });
const emit = defineEmits(["run"]);

const GOALS = [
  "Compare performance across categories",
  "See trends over time",
  "Find top performers and concentration",
  "Spot outliers and anomalies",
  "General overview",
];

const file = ref(null);
const description = ref("");
const goalChoice = ref("");
const customGoal = ref("");

const resolvedGoal = computed(() =>
  goalChoice.value === "__custom__" ? customGoal.value.trim() : goalChoice.value,
);
const canSubmit = computed(
  () => !!file.value && !!description.value.trim() && !!resolvedGoal.value,
);

function onFile(e) {
  file.value = e.target.files[0] || null;
}
function submit() {
  if (!canSubmit.value) return;
  emit("run", {
    file: file.value,
    description: description.value.trim(),
    goal: resolvedGoal.value,
  });
}
</script>

<template>
  <form class="card" @submit.prevent="submit">
    <label>
      CSV file <span class="req">*</span>
      <input type="file" accept=".csv" @change="onFile" />
    </label>

    <label>
      Description <span class="req">*</span>
      <input v-model="description" placeholder="e.g. monthly Visayas sales" />
    </label>

    <label>
      Goal <span class="req">*</span>
      <select v-model="goalChoice">
        <option value="" disabled>Choose what to focus on…</option>
        <option v-for="g in GOALS" :key="g" :value="g">{{ g }}</option>
        <option value="__custom__">Custom…</option>
      </select>
    </label>

    <label v-if="goalChoice === '__custom__'">
      Custom goal <span class="req">*</span>
      <input v-model="customGoal" placeholder="Describe what you want to learn" />
    </label>

    <button :disabled="loading || !canSubmit">
      {{ loading ? "Analyzing…" : "Run Analysis" }}
    </button>
  </form>
</template>

<style scoped>
.card {
  display: grid;
  gap: 0.75rem;
  padding: 1.25rem;
  border: 1px solid #e3e3e3;
  border-radius: 12px;
  background: #fafafa;
}
label {
  display: grid;
  gap: 0.3rem;
  font-size: 0.85rem;
  color: #444;
}
.req {
  color: #c0392b;
}
input,
select {
  padding: 0.5rem;
  border: 1px solid #ccc;
  border-radius: 8px;
  font-size: 0.95rem;
  background: #fff;
}
button {
  justify-self: start;
  padding: 0.6rem 1.2rem;
  border: 0;
  border-radius: 8px;
  background: #2456c7;
  color: #fff;
  font-weight: 600;
  cursor: pointer;
}
button:disabled {
  opacity: 0.5;
  cursor: default;
}
</style>
