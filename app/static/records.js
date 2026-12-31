"use strict";

window.GenkaRecords = (() => {
  const views = {
    monthly: {
      list: "monthly-list",
      form: "monthly-form",
      endpoint: "monthly",
      columns: [
        ["period", "年月"], ["name", "商品"], ["produced", "生産数"],
        ["sold", "販売数"], ["price", "販売単価"], ["unit_cost", "製造単価"],
      ],
    },
    expenses: {
      list: "expense-list",
      form: "expense-form",
      endpoint: "expenses",
      columns: [["period", "年月"], ["fixed_sga", "固定販売管理費（円）"], ["interest", "支払金利（円）"]],
    },
    inventory: {
      list: "inventory-list",
      columns: [
        ["code", "商品コード"], ["name", "商品"], ["opening_qty", "月初在庫"],
        ["adjustment", "調整数"], ["closing_qty", "月末在庫"],
      ],
    },
    adjustments: {
      list: "adjustment-list",
      form: "adjustment-form",
      endpoint: "inventory-adjustments",
      columns: [["period", "年月"], ["name", "商品"], ["delta", "増減数"], ["reason", "理由"]],
    },
  };
  const editable = window.companyDirectory.then(({ role }) => ["admin", "editor"].includes(role));
  const collator = new Intl.Collator("ja", { numeric: true });
  let generation = 0;

  function element(parent, tag, text = "") {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
  }

  function makeList(config) {
    const root = $(config.list);
    const toolbar = element(root, "div");
    toolbar.className = "records-toolbar";
    const input = (label, type) => {
      const field = element(element(toolbar, "label", label), "input");
      field.type = type;
      field.addEventListener("input", render);
      return field;
    };
    const search = input("検索", "search");
    const from = config.endpoint ? input("開始月", "month") : null;
    const to = config.endpoint ? input("終了月", "month") : null;
    let stock = null;
    if (!config.endpoint) {
      stock = element(element(toolbar, "label", "在庫状況"), "select");
      stock.add(new Option("すべて", ""));
      stock.add(new Option("在庫あり", "positive"));
      stock.add(new Option("在庫なし", "zero"));
      stock.addEventListener("change", render);
    }
    const clear = element(toolbar, "button", "絞り込み解除");
    clear.className = "secondary";
    clear.type = "button";
    clear.onclick = () => {
      for (const field of [search, from, to, stock]) {
        if (field) field.value = "";
      }
      render();
    };
    const count = element(toolbar, "output");
    if(config.endpoint) GenkaGrid.excel(toolbar,config.endpoint);
    const wrapper = element(root, "div");
    wrapper.className = "table-scroll";
    const table = element(wrapper, "table");
    const header = table.createTHead().insertRow();
    const body = table.createTBody();
    let rows = [], canEdit = false;
    let sortKey = config.endpoint ? "period" : "code";
    let ascending = !config.endpoint;
    const headings = config.columns.map(([key, label]) => {
      const cell = element(header, "th");
      cell.scope = "col";
      const button = element(cell, "button", label);
      button.type = "button";
      button.addEventListener("click", () => {
        ascending = sortKey === key ? !ascending : true;
        sortKey = key;
        render();
      });
      return { key, label, cell, button };
    });
    const action = config.form ? element(header, "th", "操作") : null;

    function render() {
      const keyword = search.value.trim().toLocaleLowerCase("ja");
      const visible = rows.filter(row => (
        (!keyword || Object.values(row).some(value => String(value).toLocaleLowerCase("ja").includes(keyword))) &&
        (!from?.value || row.period >= from.value) &&
        (!to?.value || row.period <= to.value) &&
        (!stock?.value || (stock.value === "positive" ? row.closing_qty > 0 : row.closing_qty === 0))
      ));
      visible.sort((left, right) => {
        const a = left[sortKey], b = right[sortKey];
        const order = typeof a === "number" && typeof b === "number" ? a - b : collator.compare(a, b);
        return ascending ? order : -order;
      });
      for (const { key, label, cell, button } of headings) {
        if (key === sortKey) cell.setAttribute("aria-sort", ascending ? "ascending" : "descending");
        else cell.removeAttribute("aria-sort");
        button.textContent = label + (key === sortKey ? (ascending ? " ▲" : " ▼") : "");
      }
      if (action) action.hidden = !canEdit;
      count.value = `${visible.length} / ${rows.length} 件`;
      body.replaceChildren();
      for (const row of visible) {
        const tr = body.insertRow();
        for (const [key] of config.columns) {
          const value = row[key];
          const cell = element(tr, "td", typeof value === "number" ? fmt(value) : value ?? "—");
          if (typeof value === "number") cell.className = "num";
        }
        if (canEdit && config.form) {
          const cell = element(tr, "td");
          const edit = element(cell, "button", "編集");
          const remove = element(cell, "button", "削除");
          edit.className = remove.className = "secondary";
          edit.type = remove.type = "button";
          edit.onclick = () => fillForm(config, row, true);
          remove.onclick = async () => {
            if (!confirm(`${row.period} ${row.name ?? ""} の登録を削除しますか？`)) return;
            remove.disabled = true;
            try {
              await api(recordPath(config, row), "DELETE");
              fillForm(config);
              notice("削除しました");
              await refresh();
            } catch (error) {
              notice(error.message, true);
              remove.disabled = false;
            }
          };
        }
      }
      if (!visible.length) body.innerHTML = rowEmpty(config.columns.length + Number(canEdit && !!config.form), "該当する登録がありません");
    }
    return (records, mayEdit = false) => {
      rows = records;
      canEdit = mayEdit;
      render();
    };
  }

  function recordPath(config, row) {
    return config.endpoint + "/" + encodeURIComponent(row.period) + (row.code ? "/" + encodeURIComponent(row.code) : "");
  }

  function fillValues(form, row) {
    for (const field of form.elements) {
      if (field.name && Object.hasOwn(row, field.name)) field.value = row[field.name];
    }
  }

  function fillForm(config, row = null, focus = false) {
    const form = $(config.form);
    form.reset();
    form.elements.period.value = row?.period ?? month.value;
    if (row) fillValues(form, row);
    if (focus) form.elements.period.focus();
  }

  for (const config of Object.values(views)) {
    config.render = makeList(config);
    if (!config.form) continue;
    const form = $(config.form);
    if (config === views.expenses) form.addEventListener("input", () => {form.dataset.dirty = "1";});
    fillForm(config);
    form.querySelector("[data-new]").onclick = () => fillForm(config, null, true);
    submit(config.form, data => {
      const { period, code, ...values } = data;
      const payload = config === views.adjustments ? values : data;
      return api(recordPath(config, { period, code }), "PUT", payload);
    });
    for (const field of [form.elements.period, form.elements.code]) {
      field?.addEventListener("change", () => {
        const period = form.elements.period.value;
        const code = form.elements.code?.value;
        const stored = config.rows?.find(row => row.period === period && row.code === code);
        fillForm(config, stored ?? { period, ...(code === undefined ? {} : { code }) });
      });
    }
    month.addEventListener("change", () => fillForm(config, config === views.expenses ? config.rows?.find(row => row.period === month.value) : null));
  }

  async function update(active, productRows, currentReport) {
    const token = ++generation;
    const config = views[active];
    if (!config) return;
    try {
      const mayEdit = await editable;
      const targets = active === "inventory" ? [views.adjustments] : [config];
      const rows = await Promise.all(targets.map(target => api(target.endpoint)));
      if (token !== generation) return;
      if (active === "inventory") config.render(currentReport.inventory);
      const names = new Map(productRows.map(product => [product.code, product.name]));
      for (const [index, target] of targets.entries()) {
        const form = $(target.form);
        form.closest("article").hidden = !mayEdit;
        const select = form.elements.code;
        if (select) {
          const selected = select.value;
          select.replaceChildren(new Option("商品を選択", ""));
          for (const product of productRows) select.add(new Option(`${product.name} (${product.code})`, product.code));
          if (names.has(selected)) select.value = selected;
        }
        target.rows = rows[index].map(record => {
          if (!record.code) return record;
          const row = { ...record, name: names.get(record.code) ?? record.code };
          if (target === views.monthly) {
            row.unit_cost = row.material + row.packaging + row.labor + row.overhead + row.outsourcing;
          }
          return row;
        });
        if (target === views.expenses && !form.dataset.loaded && !form.dataset.dirty) {
          fillForm(target, target.rows.find(row => row.period === form.elements.period.value));
          form.dataset.loaded = "1";
        }
        target.render(target.rows, mayEdit);
      }
    } catch (error) {
      if (token === generation) notice(error.message, true);
    }
  }
  return { update };
})();
