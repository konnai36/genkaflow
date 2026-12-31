"use strict";
const find = (id) => document.getElementById(id),
  results = find("results");
function fail(error) {
  find("status").textContent = error.message;
  scrollTo(0, 0);
}
async function call(path, method = "GET", body) {
  const url = new URL("/api/" + path, location.origin);
  const company = new URLSearchParams(location.search).get("company");
  if (company) url.searchParams.set("company", company);
  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json", "X-Genka-Request": "1" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "権限または入力内容を確認してください " + res.status,
    );
  return data;
}
function element(parent, tag, text) {
  const node = document.createElement(tag);
  parent.append(node);
  node.textContent =
    text == null
      ? "—"
      : typeof text === "number"
        ? text.toLocaleString("ja-JP")
        : text;
  return node;
}
function table(title, columns, rows, { localize = [], dataTitle = false } = {}) {
  const box = element(results, "article", "");
  element(box, "h2", title).translate = !dataTitle;
  const button = element(box, "button", "A4概要を印刷");
  button.onclick = () => {
    box.classList.add("printing");
    window.print();
    box.classList.remove("printing");
  };
  const wrap = element(box, "div", "");
  wrap.className = "table-scroll";
  const t = element(wrap, "table", "");
  const header = t.createTHead().insertRow();
  for (const label of Object.values(columns)) element(header, "th", label);
  const tbody = t.createTBody();
  for (const item of rows) {
    const tr = tbody.insertRow();
    for (const key of Object.keys(columns)) {
      const cell = element(element(tr, "td", ""), "span", item[key]);
      cell.translate = localize.includes(key);
    }
  }
  if (!rows.length) element(box, "p", "データがありません");
  return box;
}
async function companyInfo() {
  const d = await window.companyDirectory;
  const c = d.companies.find((c) => c.code === d.current);
  find("status").textContent = c.name + " ／ " + c.closing + "月決算";
  return d;
}
function bind(id, save) {
  const form = find(id);
  form.onsubmit = async (e) => {
    e.preventDefault();
    try {
      await save(Object.fromEntries(new FormData(form)));
      location.reload();
    } catch (error) {
      fail(error);
    }
  };
}
