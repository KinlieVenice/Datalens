import { createApp } from "vue";
import App from "./App.vue";
import "./style.css";

// Register only the ECharts pieces we use (smaller bundle than the full build).
import { use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { LineChart, BarChart, PieChart, ScatterChart } from "echarts/charts";
import {
  GridComponent,
  TooltipComponent,
  TitleComponent,
  LegendComponent,
} from "echarts/components";
import VChart from "vue-echarts";

use([
  CanvasRenderer,
  LineChart,
  BarChart,
  PieChart,
  ScatterChart,
  GridComponent,
  TooltipComponent,
  TitleComponent,
  LegendComponent,
]);

const app = createApp(App);
app.component("VChart", VChart); // <v-chart> available everywhere
app.mount("#app");
