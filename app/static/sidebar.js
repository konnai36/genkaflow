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
  shell.innerHTML = `<button id="menu-toggle" type="button" aria-expanded="false" aria-controls="rail" aria-label="メニューを開く">▶</button>
 <aside id="rail">
 <a class="brand"><span class="mark">G</span><span>GenkaFlow<small>原価・経営管理</small></span></a>
 <label class="tenant">対象会社<select id="company-choice" disabled><option>読込中…</option></select></label>
 <nav aria-label="メインメニュー"></nav>
 <div class="rail-account">
   <span class="rail-avatar" aria-hidden="true"></span>
   <span class="rail-login" translate="no"></span>
   <button class="rail-settings" type="button" aria-label="設定" aria-haspopup="dialog" title="ユーザー設定">⚙</button>
 </div></aside>
 <dialog id="user-settings" aria-labelledby="user-settings-title">
   <h2 id="user-settings-title">ユーザー設定</h2>
   <p>ログイン名 <strong id="settings-login" translate="no"></strong></p>
   <form id="settings-form">
     <label>表示言語
       <select name="language" autofocus>
         <option value="ja" lang="ja" translate="no">日本語</option>
         <option value="en" lang="en" translate="no">English</option>
       </select>
     </label>
     <div class="actions">
       <button class="primary" type="submit">保存</button>
       <button class="secondary" type="submit" formmethod="dialog">閉じる</button>
     </div>
   </form>
 </dialog>
 <button id="shortcut-help-open" type="button" aria-haspopup="dialog" aria-keyshortcuts="?" title="操作ガイド（?）">? <span>操作ガイド</span></button>
 <dialog id="shortcut-help" aria-labelledby="shortcut-help-title">
   <h2 id="shortcut-help-title">操作ガイド</h2>
   <dl>
     <dt><kbd>←</kbd> <kbd>→</kbd> / 対象年月を横スワイプ</dt><dd>対象年月の前月・翌月へ移動</dd>
     <dt><kbd>M</kbd></dt><dd>左メニューへ移動</dd>
     <dt><kbd>↑</kbd> <kbd>↓</kbd> / <kbd>Home</kbd> <kbd>End</kbd></dt><dd>メニュー内を移動、先頭・末尾へ移動</dd>
     <dt><kbd>Enter</kbd> / <kbd>Tab</kbd></dt><dd>選択した項目を開く / 次の操作へ移動</dd>
     <dt><kbd>?</kbd> / <kbd>Esc</kbd></dt><dd>操作ガイドを開く / ガイドやスマートフォンのメニューを閉じる</dd>
   </dl>
   <form method="dialog"><button class="secondary" type="submit" autofocus>閉じる</button></form>
 </dialog>`;
  shell.append(main);
  const nav = shell.querySelector("nav"),
    rail = nav.parentElement;
  const toggle = shell.querySelector("#menu-toggle");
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
    shell.classList.toggle("menu-overlay", overlay);
    toggle.setAttribute("aria-expanded", String(!hidden));
    const label = hidden ? "メニューを開く" : "メニューを折りたたむ";
    toggle.setAttribute("aria-label", label);
    toggle.title = label;
    toggle.textContent = hidden ? "▶" : "◀";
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

  toggle.onclick = () => {
    if (mobile.matches) updateMenu(!main.inert);
    else setCollapsed(!collapsed);
  };
  mobile.addEventListener("change", () => {
    const focusInRail = rail.contains(document.activeElement);
    updateMenu();
    if (focusInRail && (mobile.matches || collapsed)) toggle.focus();
  });
  const settingsDialog = shell.querySelector("#user-settings");
  const languageForm = shell.querySelector("#settings-form");
  rail.querySelector(".rail-settings").onclick = () => {
    languageForm.elements.language.value = GenkaLanguage.current;
    settingsDialog.showModal();
  };
  languageForm.addEventListener("submit", (event) => {
    if (event.submitter?.formMethod === "dialog") return;
    event.preventDefault();
    if (languageForm.elements.language.value === GenkaLanguage.current) settingsDialog.close();
    else GenkaLanguage.save(languageForm.elements.language.value);
  });
  const helpButton = shell.querySelector("#shortcut-help-open");
  const help = shell.querySelector("#shortcut-help");
  function showHelp() {
    if (!help.open) help.showModal();
  }
  helpButton.onclick = showHelp;

  function menuItems() {
    return [...nav.querySelectorAll("summary, details[open] > a")];
  }
  nav.addEventListener("keydown", (event) => {
    const items = menuItems();
    const index = items.indexOf(event.target);
    if (index === -1 || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const target = {
      ArrowUp: items[Math.max(index - 1, 0)],
      ArrowDown: items[Math.min(index + 1, items.length - 1)],
      Home: items[0],
      End: items.at(-1),
    }[event.key];
    if (!target) return;
    event.preventDefault();
    target.focus();
  });

  document.addEventListener("keydown", (event) => {
    if (help.open || settingsDialog.open || event.defaultPrevented || event.isComposing) return;
    if (event.key === "Escape" && main.inert) {
      updateMenu();
      toggle.focus();
      return;
    }
    const target = event.target;
    if (!(target instanceof HTMLElement) || event.altKey || event.ctrlKey || event.metaKey ||
        target.matches("input, textarea, select") || target.isContentEditable) return;
    if (event.key === "?") {
      event.preventDefault();
      showHelp();
    } else if (event.key.toLowerCase() === "m" && !event.repeat && !event.shiftKey) {
      event.preventDefault();
      if (mobile.matches && !main.inert) updateMenu(true);
      else if (!mobile.matches && collapsed) setCollapsed(false);
      (nav.querySelector('[aria-current="page"]') || menuItems()[0])?.focus();
    } else if (!event.shiftKey && ["ArrowLeft", "ArrowRight"].includes(event.key)) {
      const month = main.querySelector("#period");
      if (!month || nav.contains(target) || target.closest("form, .table-scroll")) return;
      event.preventDefault();
      month.dispatchEvent(new CustomEvent("genka:move-month", {detail: event.key === "ArrowLeft" ? -1 : 1}));
    }
  });
  updateMenu();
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
      a.onclick = () => {
        if (mobile.matches) {
          updateMenu();
          toggle.focus();
        }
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
      const login = rail.querySelector(".rail-login");
      login.textContent = d.login;
      shell.querySelector("#settings-login").textContent = d.login;
      login.title = d.login;
      rail.querySelector(".rail-avatar").textContent = Array.from(d.login)[0].toUpperCase();
      choice.replaceChildren();
      for (const c of d.companies.filter((c) => c.active)) {
        const option = new Option(c.name, c.code);
        option.translate = false;
        choice.add(option);
      }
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
