<script setup>
// Counts up to `value` on mount / change with an ease-out curve.
// Respects prefers-reduced-motion. Renders via the supplied `format` fn so it
// stays a mono/tabular figure that matches the rest of the UI.
import { ref, computed, watch, onMounted, onBeforeUnmount } from "vue";

const props = defineProps({
  value: { type: Number, required: true },
  format: { type: Function, default: (n) => String(n) },
  duration: { type: Number, default: 750 },
});

const display = ref(0);
const done = ref(false);
let raf = 0;

// While animating we round (avoids decimal jitter); the final frame snaps to the
// exact value so currency/decimal sums still render precisely.
const shown = computed(() => (done.value ? props.value : Math.round(display.value)));

function animate(to) {
  cancelAnimationFrame(raf);
  const reduce =
    typeof window !== "undefined" &&
    window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  if (reduce || !Number.isFinite(to)) {
    display.value = to;
    done.value = true;
    return;
  }
  const from = display.value;
  const start = performance.now();
  done.value = false;
  const step = (now) => {
    const t = Math.min(1, (now - start) / props.duration);
    const eased = 1 - Math.pow(1 - t, 3);
    display.value = from + (to - from) * eased;
    if (t < 1) raf = requestAnimationFrame(step);
    else done.value = true;
  };
  raf = requestAnimationFrame(step);
}

onMounted(() => animate(props.value));
watch(
  () => props.value,
  (v) => animate(v),
);
onBeforeUnmount(() => cancelAnimationFrame(raf));
</script>

<template>
  <span class="num">{{ format(shown) }}</span>
</template>
