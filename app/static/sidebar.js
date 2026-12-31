"use strict";
(() => {
  const groups = [
    [
      "経営分析",
      [
        ["dashboard", "ダッシュボード"],
        ["reports", "月次経営レポート"],
        ["advice", "AI経営相談"],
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
  shell.innerHTML = `<button id="menu-open" aria-expanded="false" aria-controls="rail" aria-label="メニューを開く"><span aria-hidden="true">☰</span></button>
 <aside id="rail">
 <button id="menu-close" aria-controls="rail"></button>
 <a class="brand"><span class="mark">G</span><span>GenkaFlow<small>原価・経営管理</small></span></a>
 <label class="tenant">対象会社<select id="company-choice" disabled><option>読込中…</option></select></label>
 <nav aria-label="メインメニュー"></nav>
 <div class="rail-account">
   <span class="rail-avatar" aria-hidden="true"></span>
   <span class="rail-login"></span>
   <a class="rail-settings" aria-label="設定" title="会社・事業・ユーザーの設定">⚙</a>
 </div></aside>`;
  shell.append(main);
  const nav = shell.querySelector("nav"),
    rail = nav.parentElement;
  const open = document.getElementById("menu-open"),
    close = document.getElementById("menu-close");
  const mobile = matchMedia("(max-width: 760px)");
  const storageKey = "genkaflow.menuCollapsed";
  let collapsed = false;
  try {
    collapsed = localStorage.getItem(storageKey) === "1";
  } catch {
    // The menu remains usable when browser storage is unavailable.
  }

  function updateMenu(showDrawer = false) {
    const overlay = mobile.matches && showDrawer;
    const hidden = mobile.matches ? !overlay : collapsed;
    shell.classList.toggle("menu-collapsed", !mobile.matches && collapsed);
    rail.classList.toggle("expanded", overlay);
    for (const control of [open, close]) {
      control.setAttribute("role", "switch");
      control.setAttribute("aria-label", "メニュー表示");
      control.setAttribute("aria-checked", String(!hidden));
      control.removeAttribute("aria-expanded");
    }
    main.inert = overlay;
  }

  function setCollapsed(value) {
    collapsed = value;
    try {
      localStorage.setItem(storageKey, value ? "1" : "0");
    } catch {
      // Keep the current state for this page.
    }
    updateMenu();
  }

  open.onclick = () => {
    if (mobile.matches) updateMenu(true);
    else setCollapsed(false);
    close.focus();
  };
  close.onclick = () => {
    if (mobile.matches) updateMenu();
    else setCollapsed(true);
    open.focus();
  };
  mobile.addEventListener("change", () => {
    const focusInRail = rail.contains(document.activeElement);
    const focusOnOpen = document.activeElement === open;
    updateMenu();
    if (focusInRail && mobile.matches) open.focus();
    else if (focusOnOpen && !mobile.matches && !collapsed) close.focus();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && main.inert) close.click();
  });
  updateMenu();
  const company = new URLSearchParams(location.search).get("company");
  const query = company ? "?company=" + encodeURIComponent(company) : "";
  const home = "/" + query;
  rail.querySelector(".brand").href = home;
  const settings = rail.querySelector(".rail-settings");
  settings.href = "/static/directory.html" + query;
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
      a.onclick = () => {
        if (mobile.matches) close.click();
      };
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
      document.querySelector(".period-control").hidden = [
        "products",
        "monthly",
        "expenses",
      ].includes(key);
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
      const color = d.brand?.color || "#155ac4";
      const root = document.documentElement.style;
      root.setProperty("--company", color);
      const rgb = color
        .slice(1)
        .match(/../g)
        .map((x) => parseInt(x, 16) / 255)
        .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
      root.setProperty(
        "--company-text",
        rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722 > 0.179
          ? "black"
          : "white",
      );
      if (d.brand?.logo) {
        const img = document.createElement("img");
        img.src = d.brand.logo;
        img.alt = d.companies.find((c) => c.code === d.current).name;
        img.className = "company-logo";
        rail.querySelector(".brand").replaceChildren(img);
      }
      const login = rail.querySelector(".rail-login");
      login.textContent = d.login;
      login.title = d.login;
      rail.querySelector(".rail-avatar").textContent = Array.from(
        d.login,
      )[0].toUpperCase();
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
