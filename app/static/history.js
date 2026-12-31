"use strict";
async function historyView() {
  const d = await companyInfo(),
    h = await call("history");
  find("policy").hidden = d.role !== "admin";
  find("policy").elements.solo.checked = h.policy.solo;
  find("policy").elements.warning.value = h.policy.warning;
  bind("actuals", (a) =>
    call("actuals", "PUT", { ...a, unit: +a.unit, months: +a.months }),
  );
  bind("verify", (a) =>
    call("verify?" + new URLSearchParams({ period: a.period }), "POST", {
      reason: a.reason,
    }),
  );
  bind("policy", (a) => call("policy", "PUT", { ...a, solo: !!a.solo }));
  find("actuals").hidden = !["editor", "admin"].includes(d.role);
  find("verify").hidden = !["reviewer", "admin"].includes(d.role);
  const form = find("allocate");
  for (const s of d.segments) {
    const label = element(form, "label", s.name + " 固有費（固定費内数・円）");
    const field = element(label, "input", "");
    field.type = "number";
    field.min = "0";
    field.name = s.code;
  }
  form.onsubmit = async (e) => {
    e.preventDefault();
    try {
      const { period, basis, ...costs } = Object.fromEntries(
        new FormData(form),
      );
      const direct = Object.fromEntries(
        Object.entries(costs).filter(([, v]) => +v),
      );
      const rows = await call("allocation", "POST", { period, basis, direct });
      const box = table(
        period + " 配賦試算・現行区分（円）",
        {
          segment: "事業",
          margin: "限界利益",
          before: "配賦前利益",
          common: "共通費",
          after: "配賦後利益",
        },
        rows,
      );
      box.scrollIntoView();
    } catch (err) {
      fail(err);
    }
  };
  const cols = {
    period: "期間",
    sales: "売上",
    variable: "変動費",
    fixed: "固定費",
    contribution: "限界利益",
    contribution_rate: "率%",
    operating_profit: "営業利益",
    break_even: "分岐点売上",
    safety: "余裕%",
    sources: "出典",
  };
  const series = h.series
    .reverse()
    .map((r) => ({
      ...r,
      period:
        r.year +
        (r.quarter ? " Q" + r.quarter : "年") +
        " (" +
        r.coverage +
        "/" +
        r.expected +
        ")",
    }));
  table(
    "長期実績・直近順",
    { ...cols },
    series.filter((r) => !r.quarter),
  );
  table(
    "四半期実績・直近順",
    cols,
    series.filter((r) => r.quarter),
  );
  table(
    "月次実績・直近順",
    { ...cols, change: "前月比%", flag: "警告" },
    h.monthly.reverse().map((r) => ({ ...r, flag: r.alerts.join("・") })),
  );
  if (d.role === "admin" && d.segments.length) {
    const panel = element(results, "details", "");
    element(panel, "summary", "再編前の事業 → 現行区分");
    for (const s of d.segments) {
      const row = element(panel, "form", s.code + " " + s.name),
        select = element(row, "select", "");
      select.add(new Option("比較不可", ""));
      for (const target of d.segments.filter((t) => t.active)) {
        const option = new Option(target.name, target.code);
        option.translate = false;
        select.add(option);
      }
      const old = h.correspondence.find((c) => c.previous === s.code);
      select.value = old ? old.current_code || "" : s.code;
      element(row, "button", "対応を保存");
      row.onsubmit = async (e) => {
        e.preventDefault();
        try {
          await call(
            "correspondence/" + s.code + "?target=" + select.value,
            "PUT",
          );
          location.reload();
        } catch (error) {
          fail(error);
        }
      };
    }
  }
  const drivers = h.drivers
    .reverse()
    .map((r) => ({ ...r, mapped: r.mapped || "比較不可" }));
  table(
    "商品別・前月比（円）",
    {
      period: "月",
      code: "商品",
      segment: "登録時事業",
      mapped: "比較区分",
      volume: "数量要因",
      price: "単価要因",
      sales: "売上差",
      cost: "変動費影響",
      margin: "限界利益差",
    },
    drivers.map(r => ({...r, mapped: r.mapped === "比較不可" ? GenkaLanguage.text("比較不可") : r.mapped})),
  );
  const grouped = new Map();
  for (const r of drivers.filter((r) => r.mapped !== "比較不可")) {
    const key = r.period + r.mapped;
    const row = grouped.get(key) || {
      period: r.period,
      segment: r.mapped,
      sales: 0,
      margin: 0,
    };
    row.sales += r.sales;
    row.margin += r.margin;
    grouped.set(key, row);
  }
  table(
    "事業別・前月比（比較可能な継続商品のみ）",
    { period: "月", segment: "区分", sales: "売上差", margin: "限界利益差" },
    [...grouped.values()],
  );
  table(
    "変更履歴",
    {
      recorded: "日時",
      period: "期間",
      actor: "操作者",
      action: "操作",
      detail: "内容",
    },
    h.journal,
  );
}
historyView().catch(fail);
