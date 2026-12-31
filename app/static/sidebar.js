"use strict";
(() => {
  const groups = [
    [
      "経営分析",
      [
        ["dashboard", "ダッシュボード"],
        ["reports", "月次経営レポート"],
        ["history", "長期・四半期分析"],
      ],
    ],
    [
      "計画・意思決定",
      [
        ["simulation", "利益シミュレーター"],
        ["plans", "経営予測"],
        ["decisions", "投資・撤退判断"],
      ],
    ],
    [
      "実績・在庫",
      [
        ["monthly", "生産・販売入力"],
        ["expenses", "月次経費"],
        ["inventory", "在庫数量"],
      ],
    ],
    [
      "マスター管理",
      [
        ["products", "商品マスター"],
        ["directory", "会社・事業・ユーザー"],
      ],
    ],
  ];
  const main = document.querySelector("main");
  const shell = document.createElement("div");
  shell.className = "shell";
  main.before(shell);
  shell.innerHTML = `<button id="menu-open" aria-expanded="false" aria-controls="rail">☰ メニュー</button>
 <aside id="rail">
 <button id="menu-close">閉じる ×</button>
 <a class="brand"><span class="mark">G</span><span>GenkaFlow<small>原価・経営管理</small></span></a>
 <label class="tenant">対象会社<select id="company-choice" disabled><option>読込中…</option></select></label>
 <nav aria-label="メインメニュー"></nav></aside>`;
  shell.append(main);
  const nav = shell.querySelector("nav"),
    rail = nav.parentElement;
  const open = document.getElementById("menu-open"),
    close = document.getElementById("menu-close");
  const mobile = matchMedia("(max-width: 760px)");
  function drawer(show) {
    show = show && mobile.matches;
    rail.classList.toggle("expanded", show);
    open.setAttribute("aria-expanded", String(show));
    main.inert = show;
    if (show) close.focus();
    else if (mobile.matches) open.focus();
  }
  open.onclick = () => drawer(true);
  close.onclick = () => drawer(false);
  mobile.onchange = () => drawer(false);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && main.inert) drawer(false);
  });
  const company = new URLSearchParams(location.search).get("company");
  const query = company ? "?company=" + encodeURIComponent(company) : "";
  const home = "/" + query;
  rail.querySelector(".brand").href = home;
  const pages = ["history", "plans", "decisions", "directory"];
  const page = pages.find(
    (k) => location.pathname === "/static/" + k + ".html",
  );
  const links = new Map();
  for (const [label, items] of groups) {
    const group = document.createElement("details");
    group.open = true;
    const title = document.createElement("summary");
    title.textContent = label;
    group.append(title);
    for (const [key, name] of items) {
      const a = document.createElement("a");
      a.className = "nav";
      a.textContent = name;
      a.href = pages.includes(key)
        ? "/static/" + key + ".html" + query
        : home + "#view=" + key;
      a.onclick = () => drawer(false);
      group.append(a);
      links.set(key, a);
    }
    nav.append(group);
  }
  function route() {
    const requested = location.hash.slice(6);
    const key =
      page ||
      (links.has(requested) && !pages.includes(requested)
        ? requested
        : "dashboard");
    for (const [id, a] of links) {
      a.classList.toggle("active", key === id);
      if (key === id) {
        a.setAttribute("aria-current", "page");
        a.parentElement.open = true;
      } else a.removeAttribute("aria-current");
    }
    if (!page) {
      document.querySelector(".eyebrow").textContent =
        links.get(key).parentElement.firstChild.textContent;
      document.getElementById("page-title").textContent =
        links.get(key).textContent;
      display(key);
      window.scrollTo(0, 0);
    }
  }
  window.addEventListener("DOMContentLoaded", route);
  window.addEventListener("hashchange", route);
  const choice = document.getElementById("company-choice");
  window.companyDirectory = fetch("/api/directory" + query)
    .then((r) => {
      if (!r.ok) throw Error("会社情報を取得できません");
      return r.json();
    })
    .then((d) => {
      choice.replaceChildren();
      for (const c of d.companies.filter((c) => c.active))
        choice.add(new Option(c.name, c.code));
      choice.value = d.current;
      choice.disabled = choice.options.length < 2;
      choice.onchange = () => {
        const url = new URL(location.href);
        url.searchParams.set("company", choice.value);
        location.assign(url);
      };
      return d;
    });
  window.companyDirectory.catch(() =>
    choice.replaceChildren(new Option("取得失敗")),
  );
})();
