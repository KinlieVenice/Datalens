<script setup>
import { fmtNum } from "../format";

// tables = [{ title, dimension, columns:[{label, kind, as_percent}], rows:[{dimension, values:[]}] }]
defineProps({ tables: Array });

function fmtCell(value, col) {
  if (value === null || value === undefined) return "—";
  return col.as_percent ? value.toFixed(1) + "%" : fmtNum(value);
}
</script>

<template>
  <section v-if="tables && tables.length">
    <p class="eyebrow">Breakdowns</p>
    <div v-for="(t, i) in tables" :key="i" class="table-block">
      <h3 class="wrap-anywhere">{{ t.title }}</h3>
      <p v-if="t.description" class="desc wrap-anywhere">{{ t.description }}</p>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th class="dim">{{ t.dimension }}</th>
              <th v-for="c in t.columns" :key="c.label">{{ c.label }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in t.rows" :key="row.dimension">
              <td class="dim wrap-anywhere" :title="row.dimension">{{ row.dimension }}</td>
              <td v-for="(v, j) in row.values" :key="j" class="num">
                {{ fmtCell(v, t.columns[j]) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<style scoped>
.table-block {
  margin-bottom: var(--s4);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--panel);
  box-shadow: var(--shadow);
  padding: var(--s4) var(--s5) var(--s2);
}
h3 {
  font-size: 0.95rem;
  font-weight: 600;
  margin: 0 0 var(--s1);
  color: var(--text);
}
.desc {
  font-size: 0.79rem;
  color: var(--muted);
  margin: 0 0 var(--s3);
  line-height: 1.5;
}
/* Wide tables scroll horizontally inside the card rather than pushing layout. */
.scroll {
  overflow-x: auto;
  margin: 0 calc(-1 * var(--s5));
  padding: 0 var(--s5) var(--s2);
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.86rem;
}
th,
td {
  text-align: left;
  padding: 9px var(--s3);
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
  vertical-align: top;
}
/* The dimension column holds untrusted category names — let it wrap, cap width. */
td.dim,
th.dim {
  white-space: normal;
  max-width: 280px;
  font-weight: 500;
}
td.dim {
  color: var(--text);
}
tbody tr:last-child td {
  border-bottom: 0;
}
tbody tr:hover {
  background: var(--accent-weak);
}
td.num,
th + th {
  text-align: right;
  color: var(--text);
}
th {
  color: var(--faint);
  font-weight: 500;
  font-size: 0.7rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  border-bottom: 1px solid var(--border-strong);
  position: sticky;
  top: 0;
  background: var(--panel);
}
th.dim {
  text-transform: none;
  font-size: 0.7rem;
}
</style>
