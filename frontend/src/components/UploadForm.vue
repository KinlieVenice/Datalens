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
const dragging = ref(false);
const fileInput = ref(null);

const resolvedGoal = computed(() =>
  goalChoice.value === "__custom__" ? customGoal.value.trim() : goalChoice.value,
);
const canSubmit = computed(
  () => !!file.value && !!description.value.trim() && !!resolvedGoal.value,
);

const fileMeta = computed(() => {
  if (!file.value) return "";
  const kb = file.value.size / 1024;
  return kb < 1024 ? `${kb.toFixed(0)} KB` : `${(kb / 1024).toFixed(1)} MB`;
});

function accept(f) {
  if (f && /\.csv$/i.test(f.name)) file.value = f;
}
function onPick(e) {
  accept(e.target.files[0]);
}
function onDrop(e) {
  dragging.value = false;
  accept(e.dataTransfer.files[0]);
}
function clearFile() {
  file.value = null;
  if (fileInput.value) fileInput.value.value = "";
}

function submit() {
  if (!canSubmit.value || !file.value) return;
  emit("run", {
    file: file.value,
    description: description.value.trim(),
    goal: resolvedGoal.value,
  });
}
</script>

<template>
  <form class="card" @submit.prevent="submit">
    <!-- Dropzone -->
    <div
      class="drop"
      :class="{ active: dragging, filled: !!file }"
      @click="!file && fileInput.click()"
      @dragover.prevent="dragging = true"
      @dragenter.prevent="dragging = true"
      @dragleave.prevent="dragging = false"
      @drop.prevent="onDrop"
    >
      <input
        ref="fileInput"
        type="file"
        accept=".csv"
        class="hidden-input"
        @change="onPick"
      />
      <template v-if="!file">
        <span class="drop-glyph" aria-hidden="true" />
        <p class="drop-main"><strong>Drop a CSV here</strong> or click to browse</p>
        <p class="drop-sub">Spreadsheets up to 100&nbsp;MB · 500k rows</p>
      </template>
      <template v-else>
        <div class="file-row">
          <span class="file-icon" aria-hidden="true">CSV</span>
          <span class="file-name wrap-anywhere">{{ file.name }}</span>
          <span class="file-size num">{{ fileMeta }}</span>
          <button type="button" class="file-x" @click.stop="clearFile" aria-label="Remove">✕</button>
        </div>
      </template>
    </div>

    <div class="fields">
      <label>
        <span class="lbl">Describe your data <i>*</i></span>
        <textarea
          v-model="description"
          rows="3"
          placeholder="e.g. monthly Visayas retail sales by branch, Jan–Jun 2026 — columns for date, product, units and revenue"
        />
      </label>

      <label>
        <span class="lbl">What do you want to learn? <i>*</i></span>
        <select v-model="goalChoice">
          <option value="" disabled>Choose a goal…</option>
          <option v-for="g in GOALS" :key="g" :value="g">{{ g }}</option>
          <option value="__custom__">Custom…</option>
        </select>
      </label>

      <label v-if="goalChoice === '__custom__'">
        <span class="lbl">Custom goal <i>*</i></span>
        <textarea
          v-model="customGoal"
          rows="3"
          placeholder="Describe what you want to learn — e.g. which branches are underperforming and why"
        />
      </label>
    </div>

    <button class="cta" :disabled="loading || !canSubmit">
      {{ loading ? "Analyzing…" : "Generate report" }}
    </button>
  </form>
</template>

<style scoped>
.card {
  display: grid;
  gap: var(--s4);
  text-align: left;
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: var(--shadow);
  padding: var(--s5);
}

/* Dropzone */
.drop {
  border: 1.5px dashed var(--border-strong);
  border-radius: var(--radius);
  background: var(--panel-2);
  padding: var(--s6) var(--s4);
  text-align: center;
  cursor: pointer;
  transition: border-color 0.14s, background 0.14s, transform 0.14s;
}
.drop:hover {
  border-color: var(--accent);
  background: var(--accent-weak);
}
.drop.active {
  border-color: var(--accent);
  background: var(--accent-weak);
  transform: scale(1.01);
}
.drop.filled {
  cursor: default;
  padding: var(--s3);
  text-align: left;
  border-style: solid;
  background: var(--panel);
}
.hidden-input {
  display: none;
}
.drop-glyph {
  display: inline-block;
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: var(--accent-weak);
  border: 1px solid var(--accent-line);
  position: relative;
  margin-bottom: var(--s3);
}
.drop-glyph::after {
  content: "";
  position: absolute;
  left: 50%;
  top: 9px;
  width: 2px;
  height: 13px;
  background: var(--accent);
  transform: translateX(-50%);
  box-shadow: -5px 5px 0 -1px var(--accent), 5px 5px 0 -1px var(--accent);
  border-radius: 2px;
}
.drop-main {
  margin: 0;
  font-size: 0.92rem;
  color: var(--text);
}
.drop-main strong {
  color: var(--accent-ink);
}
.drop-sub {
  margin: var(--s1) 0 0;
  font-size: 0.76rem;
  color: var(--faint);
}
.file-row {
  display: flex;
  align-items: center;
  gap: var(--s3);
  min-width: 0;
}
.file-icon {
  flex-shrink: 0;
  font-family: var(--font-mono);
  font-size: 0.62rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  color: var(--accent-ink);
  background: var(--accent-weak);
  border: 1px solid var(--accent-line);
  border-radius: 6px;
  padding: 6px 7px;
}
.file-name {
  flex: 1;
  min-width: 0;
  font-size: 0.86rem;
  color: var(--text);
  font-weight: 500;
}
.file-size {
  flex-shrink: 0;
  font-size: 0.74rem;
  color: var(--faint);
}
.file-x {
  flex-shrink: 0;
  border: 0;
  background: transparent;
  color: var(--faint);
  font-size: 0.8rem;
  cursor: pointer;
  padding: 4px;
  border-radius: 5px;
}
.file-x:hover {
  color: var(--danger);
  background: var(--danger-bg);
}

/* Fields */
.fields {
  display: grid;
  gap: var(--s3);
}
label {
  display: grid;
  gap: 6px;
  min-width: 0;
}
.lbl {
  font-size: 0.76rem;
  font-weight: 500;
  color: var(--muted);
}
.lbl i {
  color: var(--accent);
  font-style: normal;
}
input,
select,
textarea {
  width: 100%;
  min-width: 0;
  padding: 10px 12px;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  font-size: 0.9rem;
  font-family: var(--font-sans);
  background: var(--panel);
  color: var(--text);
  transition: border-color 0.12s, box-shadow 0.12s;
}
textarea {
  min-height: 76px; /* ~3 lines — signals longer answers are welcome */
  line-height: 1.5;
  resize: vertical;
}
input::placeholder,
textarea::placeholder {
  color: var(--faint);
}
input:focus,
select:focus,
textarea:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(13, 148, 136, 0.14);
}

.cta {
  padding: 12px 16px;
  border: 0;
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: #fff;
  font-weight: 600;
  font-size: 0.95rem;
  cursor: pointer;
  transition: background 0.12s, transform 0.06s;
}
.cta:hover:not(:disabled) {
  background: var(--accent-ink);
}
.cta:active:not(:disabled) {
  transform: translateY(1px);
}
.cta:disabled {
  opacity: 0.45;
  cursor: default;
}
</style>
