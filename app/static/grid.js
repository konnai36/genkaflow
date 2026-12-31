"use strict";
window.GenkaGrid = (() => {
  const collator = new Intl.Collator("ja", {
    numeric: true,
    sensitivity: "base",
  });
  function add(parent, tag, text = "", cls = "") {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = cls;
    parent.append(node);
    return node;
  }
  function button(parent, text, action, cls = "secondary") {
    const b = add(parent, "button", text, cls);
    b.type = "button";
    b.onclick = action;
    return b;
  }
  function url(path) {
    const u = new URL("/api/" + path, location.origin);
    const company = new URLSearchParams(location.search).get("company");
    if (company) u.searchParams.set("company", company);
    return u;
  }
  async function request(path, data) {
    const file = data instanceof File;
    const res = await fetch(url(path), {
      method: file ? "POST" : data ? "PUT" : "GET",
      headers: {
        "X-Genka-Request": "1",
        "Content-Type": file ? "application/octet-stream" : "application/json",
      },
      body: file ? data : JSON.stringify(data),
    });
    const result = await res.json().catch(() => ({}));
    if (!res.ok)
      throw Error(
        typeof result.detail === "string"
          ? result.detail
          : result.detail?.[0]?.loc?.slice(-1) +
              " の入力内容を確認してください",
      );
    return result;
  }
  function modal(title) {
    const box = add(document.body, "dialog", "", "grid-modal");
    box.onclose = () => box.remove();
    add(box, "h2", title);
    box.showModal();
    return box;
  }
  async function excel(bar, kind) {
    const d = await window.companyDirectory;
    const path = "excel/" + kind;
    const out = add(bar, "a", "Excel出力", "secondary");
    out.href = url(path);
    out.download = "";
    out.title = "全件を出力（絞り込み前）";
    if (!["editor", "admin"].includes(d.role)) return;
    const input = add(bar, "input");
    input.type = "file";
    input.accept = ".xlsx";
    input.hidden = true;
    button(bar, "取込", () => input.click());
    input.onchange = async () => {
      const file = input.files[0];
      if (!file) return;
      input.value = "";
      const box = modal(
        "Excel取込 ／ " + d.companies.find((c) => c.code === d.current).name,
      );
      const status = add(box, "p", "検証中…");
      const list = add(box, "div", "", "changes");
      const actions = add(box, "div", "", "grid-tools");
      const cancel = button(actions, "閉じる", () => box.close());
      try {
        const { changes } = await request(path, file);
        const created = changes.filter((c) => c.new).length;
        status.textContent =
          "新規 " +
          created +
          " 件 ／ 更新 " +
          (changes.length - created) +
          " 件。ファイルにない行は残ります。";
        for (const row of changes)
          add(
            list,
            "p",
            row.row + "行 " + row.key + " ｜ " + row.fields.join("、"),
          );
        if (!changes.length) return;
        const save = button(
          actions,
          "変更を反映",
          async () => {
            save.disabled = cancel.disabled = true;
            box.oncancel = (e) => e.preventDefault();
            try {
              await request(path + "?apply=true", file);
              if (
                kind === "companies" &&
                !(await request("directory").catch(() => null))
              )
                location.assign("/static/directory.html");
              else location.reload();
            } catch (e) {
              status.textContent = e.message;
              cancel.disabled = false;
              box.oncancel = null;
            }
          },
          "primary",
        );
      } catch (e) {
        status.textContent = e.message;
      }
    };
  }
  async function master(parent, kind, title, fields) {
    const d = await window.companyDirectory;
    const editable = ["admin", "editor"].includes(d.role);
    const panel = add(parent, "section", "", "panel master-grid");
    panel.id = "grid-" + kind;
    const bar = add(panel, "div", "", "grid-tools");
    if (kind !== "products") add(bar, "h2", title);
    let rows = [],
      sort = fields[0][0],
      dir = 1;
    const search = add(bar, "input");
    search.type = "search";
    search.placeholder = "検索";
    search.setAttribute("aria-label", title + "を検索");
    const active = fields.some(([k]) => k === "active");
    const state = active ? add(bar, "select") : null;
    if (state) {
      state.setAttribute("aria-label", title + "の状態");
      state.add(new Option("すべて", ""));
      state.add(new Option("有効", "1"));
      state.add(new Option("無効", "0"));
      state.onchange = render;
    }
    const count = add(bar, "output");
    search.oninput = render;
    if (editable && kind !== "assignments")
      button(bar, "＋ 新規", () => edit(null), "primary");
    excel(bar, kind);
    const table = add(add(panel, "div", "", "table-scroll"), "table");
    const head = table.createTHead().insertRow(),
      body = table.createTBody();
    const visible = fields.filter(([, , t]) => t !== "password");
    const headings = visible.map(([k, label]) => {
      const th = add(head, "th");
      const b = button(
        th,
        label,
        () => {
          dir = sort === k ? -dir : 1;
          sort = k;
          render();
        },
        "column-sort",
      );
      return { th, b, k, label };
    });
    if (editable) add(head, "th", "操作");
    function value(row, [k, , t]) {
      const val = row[k];
      if (t === "checkbox") return val ? "有効" : "無効";
      if (typeof t === "object" && Object.hasOwn(t, val)) return t[val];
      return val ?? "—";
    }
    function render() {
      const q = search.value.normalize("NFKC").toLowerCase().trim();
      const filtered = rows.filter(
        (row) =>
          (!state?.value || Number(row.active) === Number(state.value)) &&
          visible.some((f) =>
            String(value(row, f)).normalize("NFKC").toLowerCase().includes(q),
          ),
      );
      const field = visible.find((f) => f[0] === sort);
      filtered.sort(
        (a, b) => dir * collator.compare(value(a, field), value(b, field)),
      );
      for (const { th, b, k, label } of headings) {
        th.setAttribute(
          "aria-sort",
          k === sort ? (dir === 1 ? "ascending" : "descending") : "none",
        );
        b.textContent = label + (k === sort ? (dir === 1 ? " ↑" : " ↓") : "");
      }
      count.value = filtered.length + " / " + rows.length + " 件";
      body.replaceChildren();
      for (const row of filtered) {
        const tr = body.insertRow();
        for (const field of visible) {
          const v = value(row, field);
          const td = add(
            tr,
            "td",
            typeof v === "number" ? v.toLocaleString("ja-JP") : v,
          );
          if (field[2] === "checkbox")
            td.className = row.active ? "enabled" : "disabled";
        }
        if (editable) button(tr.insertCell(), "編集", () => edit(row));
      }
      if (!filtered.length)
        add(body.insertRow(), "td", "該当なし").colSpan = head.cells.length;
    }
    function edit(row) {
      const box = modal(title + " ／ " + (row ? "編集" : "新規"));
      const form = add(box, "form");
      for (const [key, label, type] of fields) {
        if (type === "display") continue;
        const wrap = add(form, "label", label);
        const input = add(wrap, typeof type === "object" ? "select" : "input");
        if (typeof type === "object") {
          if (!row?.[key]) input.add(new Option("選択してください", ""));
          for (const [v, name] of Object.entries(type))
            input.add(new Option(name, v));
        } else input.type = type || "text";
        input.name = key;
        if (type === "checkbox") {
          input.checked = row ? !!row[key] : true;
          input.setAttribute("role", "switch");
        } else if (row?.[key] != null) input.value = row[key];
        input.readOnly = !!row && key === fields[0][0];
        input.required = !["date", "password", "checkbox"].includes(type);
        if (type === "password") {
          input.autocomplete = "new-password";
          input.placeholder = "新規・所属変更時は12文字以上";
        }
        if (type === "number") {
          input.min = key === "closing" ? 1 : 0;
          input.max = key === "closing" ? 12 : 1000000;
        }
      }
      if (kind === "products")
        add(form, "small", "初期在庫は最初の月次実績より前の数量です。");
      const msg = add(form, "output", "", "negative");
      const actions = add(form, "div", "", "grid-tools");
      button(actions, "取消", () => box.close());
      const save = add(actions, "button", "保存", "primary");
      form.onsubmit = async (e) => {
        e.preventDefault();
        const data = Object.fromEntries(new FormData(form));
        if (active) data.active = form.elements.active.checked;
        for (const k in data)
          if (data[k] === "" && k !== "password") data[k] = null;
        if (
          !row &&
          rows.some((r) => r[fields[0][0]] === data[fields[0][0]]?.trim())
        ) {
          msg.textContent = "登録済みです。編集を選んでください";
          return;
        }
        let path = kind;
        if (kind === "products") path += "/" + encodeURIComponent(data.code);
        if (kind === "assignments")
          path =
            "assign/" +
            encodeURIComponent(data.product) +
            "/" +
            encodeURIComponent(data.segment);
        save.disabled = true;
        try {
          await request(path, data);
          if (kind === "companies" && d.current === data.code && !data.active)
            location.assign("/static/directory.html");
          else location.reload();
        } catch (err) {
          msg.textContent = err.message;
          save.disabled = false;
        }
      };
      form.querySelector(":not([readonly]):is(input,select)")?.focus();
    }
    return (data) => {
      rows = data;
      render();
    };
  }
  return { master, excel, request, add, button };
})();
