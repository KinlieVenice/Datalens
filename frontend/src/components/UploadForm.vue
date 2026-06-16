<script setup>
import { ref } from "vue";

defineProps({ loading: Boolean });
const emit = defineEmits(["run"]);

const file = ref(null);
const description = ref("");
const goal = ref("");

function onFile(e) {
  file.value = e.target.files[0] || null;
}
function submit() {
  if (!file.value) return;
  emit("run", {
    file: file.value,
    description: description.value,
    goal: goal.value,
  });
}
</script>

<template>
  <form class="card" @submit.prevent="submit">
    <label>
      CSV file
      <input type="file" accept=".csv" @change="onFile" />
    </label>
    <label>
      Description (optional)
      <input v-model="description" placeholder="e.g. monthly Visayas sales" />
    </label>
    <label>
      Goal (optional)
      <input v-model="goal" placeholder="e.g. compare by branch" />
    </label>
    <button :disabled="loading || !file">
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
input {
  padding: 0.5rem;
  border: 1px solid #ccc;
  border-radius: 8px;
  font-size: 0.95rem;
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
