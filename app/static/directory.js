"use strict";
const root = document.querySelector("#masters"),
  msg = document.querySelector("#status");
async function request(path, data) {
  const res = await fetch(
    "/api/" + path + location.search,
    data
      ? {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
            "X-Genka-Request": "1",
          },
          body: JSON.stringify(data),
        }
      : {},
  );
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw Error(
      typeof error.detail === "string"
        ? error.detail
        : "入力内容と権限を確認してください (" + res.status + ")",
    );
  }
  return res.json();
}
function add(parent, tag, text = "") {
  const x = document.createElement(tag);
  x.textContent = text;
  parent.append(x);
  return x;
}
function showError(e) {
  msg.textContent = e.message;
  msg.scrollIntoView();
}
async function load() {
  const d = await window.companyDirectory;
  const roles = {
    admin: "全社管理者",
    editor: "入力者",
    viewer: "閲覧者",
    reviewer: "検証者",
  };
  msg.textContent =
    d.companies.find((c) => c.code === d.current).name + " ／ " + roles[d.role];
  function panel(title, path, rows, fields) {
    const section = add(root, "section");
    add(section, "h2", title);
    for (const row of [...rows, null]) {
      const form = add(section, "form");
      for (const [key, label, type] of fields) {
        const wrap = add(form, "label", label);
        const field = add(wrap, typeof type === "object" ? "select" : "input");
        if (field.tagName === "SELECT") {
          for (const [value, text] of Object.entries(type)) {
            const option = new Option(text, value);
            if (key === "company") option.translate = false;
            field.add(option);
          }
        } else field.type = type || "text";
        field.name = key;
        if (type === "checkbox") field.checked = row ? !!row[key] : true;
        else if (row && row[key] != null) field.value = row[key];
        field.readOnly = !!row && ["code", "login"].includes(key);
        field.required = !["date", "checkbox", "password"].includes(type);
        if (type === "password") field.autocomplete = "new-password";
      }
      add(form, "button", row ? "保存" : "新規登録");
      form.onsubmit = async (event) => {
        event.preventDefault();
        const data = Object.fromEntries(new FormData(form));
        data.active = form.elements.active.checked;
        for (const key of Object.keys(data))
          if (!data[key] && key !== "password" && key !== "active")
            data[key] = null;
        try {
          await request(path, data);
          location.reload();
        } catch (e) {
          showError(e);
        }
      };
    }
  }
  const common = [
      ["code", "コード（英大文字・数字・_）"],
      ["name", "名称"],
    ],
    active = ["active", "有効", "checkbox"];
  if (d.role === "admin") {
    panel("会社", "companies", d.companies, [
      ...common,
      ["closing", "決算月", "number"],
      ["founded", "創業日", "date"],
      active,
    ]);
    delete roles.admin;
    panel("ユーザー", "users", d.users, [
      ["login", "ログイン名"],
      [
        "company",
        "所属",
        Object.fromEntries(d.companies.map((c) => [c.code, c.name])),
      ],
      ["role", "権限", roles],
      ["password", "新パスワード", "password"],
      active,
    ]);
  }
  if (["admin", "editor"].includes(d.role)) {
    panel("事業セグメント", "segments", d.segments, [
      ...common,
      ["starts", "適用開始", "date"],
      ["ends", "適用終了", "date"],
      active,
    ]);
    const products = await request("products");
    if (products.length && d.segments.some((s) => s.active)) {
      add(root, "h2", "商品と事業の対応");
      for (const p of products) {
        const form = add(root, "form");
        add(form, "span", p.name).translate = false;
        const select = add(form, "select");
        select.add(new Option("事業を選択", ""));
        for (const s of d.segments) {
          const option = new Option(s.name + (s.active ? "" : GenkaLanguage.text("（無効）")), s.code);
          option.translate = false;
          select.add(option);
        }
        select.value =
          d.assignments.find((a) => a.product === p.code)?.segment || "";
        select.required = true;
        add(form, "button", "保存");
        form.onsubmit = async (e) => {
          e.preventDefault();
          try {
            await request(
              "assign/" + encodeURIComponent(p.code) + "/" + select.value,
              {},
            );
            location.reload();
          } catch (e) {
            showError(e);
          }
        };
      }
    }
  } else for (const s of d.segments) add(root, "p", s.code + " " + s.name);
}
load().catch(showError);
