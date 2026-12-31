"use strict";
async function decisionsView() {
  const user = await companyInfo();
  const plans = await call("plans"),
    reviews = await call("decisions");
  const form = find("review"),
    select = form.elements.plan;
  const labels = {
    criteria: "継続・再検討・中止基準（費用・期限・採算・資金）",
    technology: "技術目標・実現性",
    market: "市場ニーズ・支払意思・競合",
    risk: "リスク",
    beneficiary: "誰に",
    value: "どんな社会的価値を提供するか",
    evidence: "根拠・実績",
    resource: "商品・材料・端材・副産物・技術・ノウハウ",
    reuse: "転用可能性",
    reason: "判断理由・仮説",
    outcome: "結果・原因（任意）",
    lesson: "教訓（任意）",
  };
  for (const [key, label] of Object.entries(labels)) {
    const field = element(element(form, "label", label), "textarea", "");
    field.name = key;
    field.required = !["outcome", "lesson"].includes(key);
    field.maxLength = 600;
  }
  const button = element(form, "button", "履歴に追記");
  const portfolio = [];
  for (const p of plans) {
    const a = p.inputs,
      s = p.projection["標準"],
      r = reviews.find((r) => r.plan === p.id)?.record;
    const name = "#" + p.id + " " + a.name;
    select.add(new Option(name, p.id));
    const amount = a.capital + a.research * a.duration;
    const check = element(
      element(find("candidates"), "label", name + " "),
      "input",
      "",
    );
    check.type = "checkbox";
    check.value = amount;
    portfolio.push({
      name,
      period: a.start + "〜" + (a.start + a.years - 1),
      amount,
      profit: s.years.reduce((sum, v) => sum + v.profit, 0),
      payback: s.payback,
      minimum: s.minimum,
      risk: r?.risk,
      value: r?.value,
      action: r?.action,
    });
  }
  function balance() {
    const total = [
      ...document.querySelectorAll("#candidates input:checked"),
    ].reduce((sum, c) => sum + Number(c.value), 0);
    const remaining = Number(find("budget").value) - total;
    find("balance").textContent =
      "必要額 " +
      total.toLocaleString() +
      " 円 ／ " +
      (remaining < 0 ? "予算超過 " : "残額 ") +
      Math.abs(remaining).toLocaleString() +
      " 円";
  }
  find("budget").oninput = balance;
  find("candidates").onchange = balance;
  balance();
  table(
    "投資候補・標準予測",
    {
      name: "案件",
      period: "期間",
      amount: "必要額",
      profit: "累計利益",
      payback: "回収年",
      minimum: "最低現金",
      risk: "リスク",
      value: "社会的価値",
      action: "方針",
    },
    portfolio,
    { localize: ["action"] },
  );
  find("editor").hidden =
    !plans.length || !["editor", "admin"].includes(user.role);
  if (!plans.length)
    element(results, "p", "先に経営予測で案件を保存してください。");
  let reference = null;
  async function refresh() {
    button.disabled = true;
    const id = select.value;
    const tip = await call("suggest?plan=" + id);
    if (select.value !== id) return;
    reference = tip?.id ?? null;
    find("tip").textContent = tip
      ? "類似事例 #" +
        tip.id +
        "（距離 " +
        tip.distance +
        "、市場や技術の差は未考慮） " +
        tip.text
      : "他案件の結果と教訓が蓄積されると類似事例を表示します。";
    form.elements.adoption.value = "保留";
    form.elements.adoption.disabled = !tip;
    const old = reviews.find((r) => r.plan === +id)?.record;
    for (const key of Object.keys(labels))
      form.elements[key].value = old?.[key] || "";
    button.disabled = false;
  }
  select.onchange = () => refresh().catch(fail);
  if (plans.length) await refresh();
  bind("review", (a) => call("decisions", "POST", { ...a, reference }));
  for (const r of reviews) {
    const a = r.record;
    const p = plans.find((x) => x.id === r.plan);
    const rows = Object.entries(labels).map(([key, label]) => ({
      label,
      value: a[key],
    }));
    rows.push(
      { label: "次回見直し", value: a.next_review },
      {
        label: "提案・採否",
        value: (a.suggestion?.text || GenkaLanguage.text("なし")) + " ／ " + GenkaLanguage.text(a.adoption),
      },
    );
    table(
      "#" +
        r.id +
        " " +
        r.created +
        " " +
        r.author +
        " ／ 予測 #" +
        r.plan +
        " " +
        p.inputs.name +
        " ／ " +
        GenkaLanguage.text(a.action),
      { label: "判断記録", value: "内容" },
      rows,
      { localize: ["label"], dataTitle: true },
    );
  }
}
decisionsView().catch(fail);
