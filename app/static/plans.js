"use strict";
const fields = {
  name: ["案件名", "架空・新製品"],
  source: ["根拠・仮説", "架空の条件"],
  start: ["開始年", 2026],
  years: ["予測年数", 10],
  quantity: ["初年度販売数", 10000],
  growth: ["自然増減率 %", 1],
  price: ["販売単価", 1000],
  material: ["単位変動費", 350],
  payroll: ["年間給与", 4000000],
  maintenance: ["年間設備維持費", 500000],
  other: ["その他年間固定費", 1000000],
  repayment: ["年間元本返済", 700000],
  cash: ["期首現金", 6000000],
  reserve: ["最低手元資金", 1500000],
  budget: ["総投資予算", 5000000],
  capital: ["初期設備投資", 2000000],
  research: ["年間研究費", 800000],
  duration: ["研究年数", 2],
  launch: ["効果開始・年目", 3],
  low: ["悲観 数量効果 %", -5],
  base: ["標準 数量効果 %", 15],
  high: ["楽観 数量効果 %", 30],
};
async function init() {
  await companyInfo();
  const plans = await call("plans");
  for (const [key, [label, value]] of Object.entries(fields)) {
    const input = element(element(find("plan"), "label", label), "input", "");
    input.name = key;
    input.type = typeof value === "number" ? "number" : "text";
    input.value = value;
    input.required = true;
  }
  element(find("plan"), "button", "4シナリオを新規保存");
  bind("plan", (a) => call("plans", "POST", a));
  plans.forEach((p, i) =>
    find("versions").add(
      new Option("#" + p.id + " " + p.inputs.name + " " + p.created, i),
    ),
  );
  function draw() {
    const p = plans[+find("versions").value];
    if (!p) return;
    results.replaceChildren();
    for (const [k, v] of Object.entries(p.inputs))
      find("plan").elements[k].value = v;
    const set = Object.entries(p.projection);
    const title =
      p.inputs.name +
      " " +
      p.inputs.start +
      "年から" +
      p.inputs.years +
      "年 ／ " +
      p.inputs.source;
    const box = table(
      title,
      {
        name: "予測",
        minimum: "最低現金",
        payback: "回収年数",
        available: "設備投資上限",
        alarm: "警告",
        diff: "期末現金差（対見送り）",
      },
      set.map(([name, s]) => ({
        ...s,
        name,
        diff: s.years.at(-1).difference,
        alarm: [s.short ? "資金不足" : "", s.over ? "予算超過" : ""].join(" "),
      })),
      { localize: ["name", "alarm"], dataTitle: true },
    );
    const canvas = element(box, "canvas", "");
    canvas.width = 940;
    canvas.height = 320;
    canvas.style.width = "100%";
    const ctx = canvas.getContext("2d"),
      values = set.flatMap(([, s]) => s.years.map((r) => r.cash));
    const min = Math.min(0, ...values),
      max = Math.max(1, ...values);
    const y = (v) => 270 - (205 * (v - min)) / (max - min);
    ctx.font = "16px sans-serif";
    ctx.fillText(GenkaLanguage.text("年末現金（円）"), 10, 24);
    for (const v of new Set([min, 0, max])) {
      ctx.fillText(v.toLocaleString(), 0, y(v));
      ctx.fillRect(170, y(v), 750, 1);
    }
    set.forEach(([name, s], i) => {
      ctx.fillStyle = ctx.strokeStyle = [
        "#536274",
        "#bf4924",
        "#1864cc",
        "#02816b",
      ][i];
      ctx.lineWidth = 3;
      ctx.fillText(GenkaLanguage.text(name), 230 + i * 150, 24);
      ctx.beginPath();
      s.years.forEach((r, j) => {
        const x = 180 + (730 * j) / Math.max(1, s.years.length - 1);
        ctx.lineTo(x, y(r.cash));
        ctx.fillRect(x - 3, y(r.cash) - 3, 6, 6);
        if (!i && j % Math.ceil(s.years.length / 12) === 0)
          ctx.fillText(r.year, x - 15, 304);
      });
      ctx.stroke();
      table(
        title + " ／ " + GenkaLanguage.text(name),
        {
          year: "年",
          sales: "売上",
          profit: "利益試算",
          cash: "年末現金",
          difference: "対見送り差",
          flag: "警告",
        },
        s.years.map((r) => ({ ...r, flag: r.short ? "資金不足" : "" })),
        { localize: ["flag"], dataTitle: true },
      );
    });
  }
  find("versions").onchange = draw;
  draw();
}
init().catch(fail);
