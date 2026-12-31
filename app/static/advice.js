"use strict";
(() => {
  const review = $("generate-review"),
    ask = $("ask"),
    send = ask.querySelector("button");
  const state = $("ai-state"),
    question = $("question");
  let serial = 0,
    period,
    busy = false;
  function disable() {
    review.disabled = send.disabled = true;
  }
  function summary({ current: c, previous, year }) {
    if (!c.has_activity) {
      $("quick-review").textContent =
        "生産・販売実績がありません。最新実績に移動するか、対象年月を変更してください。";
      $("comparisons").replaceChildren();
      return;
    }
    const notes = [];
    if (previous.has_activity) {
      const delta = c.sales - previous.sales;
      notes.push(
        delta
          ? "前月より売上が" +
              yen(Math.abs(delta)) +
              (delta > 0 ? "増加。" : "減少。") +
              "販売数量と単価の変化を分けて確認しましょう。"
          : "売上は前月と同額です。",
      );
    }
    if (!c.expense_entered)
      notes.push(
        "月次経費が未入力です。固定費と金利を入力すると利益を試算できます。",
      );
    else if (c.break_even != null) {
      const margin = c.sales - c.break_even;
      notes.push(
        (margin >= 0
          ? "損益分岐点を上回る売上額は"
          : "損益分岐点までの不足額は") +
          yen(Math.abs(margin)) +
          "です。",
      );
    } else
      notes.push(
        "損益分岐点を算出できません。販売単価と変動費を確認してください。",
      );
    $("quick-review").textContent = notes.join(" ");
    $("comparisons").innerHTML =
      "<table><thead><tr><th>年月</th><th>売上高</th><th>貢献利益率</th><th>営業利益（試算）</th></tr></thead><tbody>" +
      [c, previous, year]
        .map(
          (r) =>
            "<tr><td>" +
            esc(r.period) +
            "</td><td>" +
            yen(r.sales) +
            "</td><td>" +
            pct(r.contribution_rate) +
            "</td><td>" +
            yen(r.operating_profit) +
            "</td></tr>",
        )
        .join("") +
      "</tbody></table>";
  }
  async function load() {
    const id = ++serial,
      next = month.value;
    disable();
    if (next !== period || view !== "advice") {
      question.value = "";
      $("answer").textContent = "";
    }
    period = next;
    for (const key of [
      "quick-review",
      "review-text",
      "comparisons",
      "ai-meter",
    ])
      $(key).replaceChildren();
    if (view !== "advice") return;
    if (!period) {
      state.textContent = "対象年月を選択してください";
      return;
    }
    state.textContent = "集計中…";
    try {
      const s = await api("advice?period=" + encodeURIComponent(period));
      if (id !== serial) return;
      summary(s);
      const u = s.usage;
      $("ai-meter").textContent =
        s.month +
        " 利用量（会社合計）　入力 " +
        fmt(u.incoming) +
        " ／ 出力 " +
        fmt(u.outgoing) +
        "　上限 " +
        fmt(s.limit) +
        " トークン　予約 " +
        fmt(u.pending) +
        "　推定 $" +
        u.usd.toFixed(5);
      const ready = s.provider && s.allowed && s.current.has_activity && !busy;
      state.textContent = !s.provider
        ? "AI未設定 · 集計のみ利用できます"
        : s.provider.join(" / ") +
          (!s.allowed
            ? " · 生成にはパスワード設定済みの管理者が必要です"
            : busy
              ? " · 生成中…"
              : "");
      $("review-text").textContent =
        s.review ||
        "対象月の強みと課題、優先する改善策をまとめます。同じ集計の講評は再利用します。";
      review.hidden = Boolean(s.review);
      review.disabled = !ready || !!s.review;
      send.disabled = !ready;
    } catch (e) {
      if (id === serial) state.textContent = e.message;
    }
  }
  async function run(isReview) {
    const target = isReview ? "review-text" : "answer",
      start = period,
      q = question.value.trim();
    if (
      busy ||
      (isReview ? review.disabled : send.disabled) ||
      start !== month.value ||
      (!isReview && !q)
    )
      return;
    busy = true;
    disable();
    const id = ++serial;
    $(target).textContent = "生成中…";
    try {
      const result = await api(
        "advice",
        "POST",
        isReview ? { period } : { period, question: q },
      );
      if (id === serial)
        $(target).textContent = isReview
          ? result.text
          : q + "\n\n" + result.text;
    } catch (e) {
      if (id === serial) {
        $(target).textContent = "";
        state.textContent = e.message;
        busy = false;
        send.disabled = false;
        review.disabled = false;
        return;
      }
    }
    busy = false;
    await load();
  }
  review.onclick = () => run(true);
  ask.onsubmit = (e) => {
    e.preventDefault();
    run(false);
  };
  month.addEventListener("change", load);
  window.loadAdvice = load;
})();
