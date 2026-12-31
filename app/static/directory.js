"use strict";
(async () => {
  const d = await window.companyDirectory;
  const root = document.getElementById("masters");
  const { master, add, button, request } = GenkaGrid;
  const active = ["active", "有効", "checkbox"];
  const common = [
    ["code", "コード"],
    ["name", "名称"],
  ];
  const company = d.companies.find((c) => c.code === d.current);
  if (d.role === "admin") {
    const bar = add(root, "div", "", "grid-tools brand-tools");
    add(bar, "strong", company.name);
    const color = add(add(bar, "label", "テーマ色"), "input");
    color.type = "color";
    color.value = d.brand.color;
    const img = add(bar, "img");
    img.alt = "ロゴ";
    let logo = d.brand.logo;
    function preview() {
      img.hidden = !logo;
      if (logo) img.src = logo;
    }
    preview();
    const file = add(bar, "input");
    file.type = "file";
    file.accept = "image/png,image/jpeg";
    file.hidden = true;
    button(bar, "ロゴ選択", () => file.click());
    file.onchange = () => {
      const f = file.files[0];
      file.value = "";
      if (!f) return;
      if (f.size > 1024 * 1024) {
        alert("1MB以内のPNG・JPEGを指定してください");
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        logo = reader.result;
        preview();
      };
      reader.readAsDataURL(f);
    };
    button(bar, "ロゴ解除", () => {
      logo = "";
      preview();
    });
    button(
      bar,
      "外観を保存",
      async () => {
        try {
          await request("brand", { color: color.value, logo });
          location.reload();
        } catch (e) {
          alert(e.message);
        }
      },
      "primary",
    );
    (
      await master(root, "companies", "会社", [
        ...common,
        ["closing", "決算月", "number"],
        ["founded", "創業日", "date"],
        active,
      ])
    )(d.companies);
  }
  (
    await master(root, "segments", "事業", [
      ...common,
      ["starts", "開始日", "date"],
      ["ends", "終了日", "date"],
      active,
    ])
  )(d.segments);
  if (d.role === "admin") {
    (
      await master(root, "users", "ユーザー", [
        ["login", "ログイン名"],
        [
          "company",
          "所属",
          Object.fromEntries(d.companies.map((c) => [c.code, c.name])),
        ],
        [
          "role",
          "権限",
          { viewer: "閲覧者", editor: "入力者", reviewer: "検証者" },
        ],
        ["password", "新パスワード", "password"],
        active,
      ])
    )(d.users);
  }
  const products = await request("products");
  if (products.length) {
    const segs = Object.fromEntries(
      d.segments.map((s) => [s.code, s.name + (s.active ? "" : "（無効）")]),
    );
    const assigned = new Map(d.assignments.map((a) => [a.product, a.segment]));
    (
      await master(root, "assignments", "商品と事業", [
        ["product", "商品コード"],
        ["productName", "商品名", "display"],
        ["segment", "事業", segs],
      ])
    )(
      products.map((p) => ({
        product: p.code,
        productName: p.name,
        segment: assigned.get(p.code),
      })),
    );
  }
})().catch((e) => (document.getElementById("status").textContent = e.message));
