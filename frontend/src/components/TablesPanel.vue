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
    <h2>Breakdowns</h2>
    <div v-for="(t, i) in tables" :key="i" class="table-block">
      <h3>{{ t.title }}</h3>
      <p v-if="t.description" class="desc">{{ t.description }}</p>
      <table>
        <thead>
          <tr>
            <th>{{ t.dimension }}</th>
            <th v-for="c in t.columns" :key="c.label">{{ c.label }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in t.rows" :key="row.dimension">
            <td>{{ row.dimension }}</td>
            <td v-for="(v, j) in row.values" :key="j" class="num">
              {{ fmtCell(v, t.columns[j]) }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
h2 {
  font-size: 1.1rem;
  margin: 1.5rem 0 0.5rem;
}
.table-block {
  margin-bottom: 1.25rem;
}
h3 {
  font-size: 0.9rem;
  margin: 1rem 0 0.2rem;
  color: #444;
}
.desc {
  font-size: 0.78rem;
  color: #777;
  margin: 0 0 0.4rem;
  line-height: 1.4;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
}
th,
td {
  text-align: left;
  padding: 0.4rem 0.5rem;
  border-bottom: 1px solid #eee;
  white-space: nowrap;
}
td.num,
th + th {
  text-align: right;
}
th {
  color: #777;
  font-weight: 600;
}
</style>
