"use client";

import { motion } from "framer-motion";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { chartTheme, useIsDark } from "../lib/useTheme";

// From model/artifacts/metrics.json (python model/train.py): mean over
// 5-fold cross-validation grouped by speaker. Regenerate after retraining.
const RESULTS = [
  { combo: "Baseline", acc: 31.2, f1: 9.5 },
  { combo: "Logistic Reg.", acc: 31.7, f1: 28.4 },
  { combo: "Linear SVM", acc: 32.1, f1: 28.4 },
  { combo: "Random Forest", acc: 32.6, f1: 26.7 },
  { combo: "Grad. Boosting", acc: 31.1, f1: 23.8 },
  { combo: "Stacking", acc: 35.7, f1: 23.5 },
  { combo: "Naive Bayes", acc: 31.9, f1: 18.0 },
];

export default function Science() {
  const dark = useIsDark();
  const t = chartTheme(dark);

  const accPalette = dark
    ? ["#64d2ff", "#0a84ff", "#bf5af2"]
    : ["#c8d4e3", "#6fbfff", "#0071e3"];

  return (
    <section id="science" className="py-24 bg-apple-bg dark:bg-[#050508]">
      <div className="max-w-6xl mx-auto px-6">
        <div className="text-center mb-12">
          <p className="text-sm uppercase tracking-[0.18em] text-apple-blue font-medium">
            Science
          </p>
          <h2 className="mt-2 font-display text-4xl md:text-5xl font-semibold tracking-tight">
            Measured on speakers the model never saw.
          </h2>
          <p className="mt-4 text-apple-gray max-w-2xl mx-auto">
            Six TF-IDF classifiers and a majority-class baseline, scored with
            5-fold cross-validation grouped by speaker, so no speaker appears in
            both training and test data. Accuracy and macro-F1 over five
            confidence levels (2,757 utterances, 115 speakers).
            Predicting confidence from words alone is hard: the best model is
            well above the baseline on macro-F1 but only slightly on accuracy.
          </p>
        </div>

        <motion.div
          initial={{ opacity: 0, y: 24 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
          className="glass rounded-3xl p-6 md:p-8 shadow-soft"
        >
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={RESULTS} margin={{ left: 0, right: 16, top: 12, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={t.grid} />
                <XAxis
                  dataKey="combo"
                  tick={{ fontSize: 11, fill: t.tick }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  domain={[0, 50]}
                  unit="%"
                  tick={{ fontSize: 11, fill: t.tick }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  cursor={{ fill: t.cursor }}
                  contentStyle={{
                    borderRadius: 12,
                    border: t.tooltipBorder,
                    boxShadow: t.tooltipShadow,
                    background: t.tooltipBg,
                    color: t.tooltipText,
                  }}
                  labelStyle={{ color: t.tooltipText }}
                  itemStyle={{ color: t.tooltipText }}
                />
                <Bar dataKey="acc" name="Accuracy %" radius={[8, 8, 0, 0]}>
                  {RESULTS.map((_, i) => (
                    <Cell key={i} fill={accPalette[i % accPalette.length]} />
                  ))}
                </Bar>
                <Bar dataKey="f1" name="Macro-F1 %" radius={[8, 8, 0, 0]} fill={t.f1Bar} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-6 grid sm:grid-cols-3 gap-4 text-[13px]">
            <Stat label="Utterances" value="2,757 (115 speakers)" />
            <Stat label="Classes" value="5 (Very Low – Very High)" />
            <Stat label="Deployed model" value="TF-IDF + Logistic Regression" />
            <Stat label="Macro-F1" value="0.284 ± 0.019" />
            <Stat label="Accuracy" value="0.317 ± 0.018" />
            <Stat label="Baseline macro-F1" value="0.095" />
          </div>
        </motion.div>
      </div>
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="uppercase tracking-wider text-apple-gray text-[11px]">
        {label}
      </div>
      <div className="mt-1 font-display font-semibold">{value}</div>
    </div>
  );
}
