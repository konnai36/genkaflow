"use strict";

const GenkaLanguage = (() => {
  const cookie = "genkaflow_language";
  const current = document.cookie.split(";").some(part => part.trim() === cookie + "=en") ? "en" : "ja";
  document.documentElement.lang = current;
  const english = new Map(`
ユーザー設定|User settings
設定|Settings
表示言語|Display language
ログイン名|Signed-in user
保存|Save
閉じる|Close
メニューを開く|Open menu
メニューを折りたたむ|Collapse menu
メインメニュー|Main menu
対象会社|Company
読込中…|Loading…
取得失敗|Unavailable
会社情報を取得できません|Could not load company information
操作ガイド|Keyboard and touch help
操作ガイド（?）|Keyboard and touch help (?)
対象年月を横スワイプ|Swipe across the month selector
対象年月の前月・翌月へ移動|Go to the previous or next month
左メニューへ移動|Focus the main menu
メニュー内を移動、先頭・末尾へ移動|Move through the menu or jump to its first or last item
選択した項目を開く / 次の操作へ移動|Open the selected item / focus the next control
操作ガイドを開く / ガイドやスマートフォンのメニューを閉じる|Open help / close help or the mobile menu
経営分析|Business analysis
経営管理|Business management
原価・経営管理|Cost and business management
ダッシュボード|Dashboard
月次経営レポート|Monthly report
長期・四半期分析|Long-term and quarterly analysis
計画・意思決定|Planning and decisions
利益シミュレーター|Profit simulator
経営予測|Forecasts
投資・撤退判断|Investment and exit decisions
実績・在庫|Actuals and inventory
生産・販売入力|Production and sales
月次経費|Monthly expenses
在庫数量|Inventory quantities
マスター管理|Master data
商品マスター|Products
会社・事業・ユーザー|Companies, segments and users
対象年月|Reporting month
前月|Previous month
翌月|Next month
今月|This month
前月（←）|Previous month (←)
翌月（→）|Next month (→)
対象年月を選択してください|Select a reporting month
項目名にマウスを重ねるか、キーボードでフォーカスすると説明が表示されます。|Hover over or focus a label to see its description.
経営データを登録しましょう|Add business data
商品を登録して生産・販売数量と月次経費を入力すると、採算が自動計算されます。|Add products, monthly production and sales, and monthly expenses to calculate profitability.
架空サンプルを投入|Load fictional sample data
架空サンプルを登録しました|Sample data loaded
架空のサンプル商品・実績・費用を登録しますか？|Load fictional products, actuals, and expenses?
売上と収益の推移|Sales and profit trends
売上高と営業利益の推移|Sales and operating profit trends
売上・収益の推移|Sales and profit trends
対象月を含む直近12か月・単位：万円|12 months through the reporting month (¥10,000)
月次レポート|Monthly report
グラフ期間|Chart period
表示期間|Period
月別・1年|Monthly · 1 year
月別・2年|Monthly · 2 years
年別・2年|Yearly · 2 years
商品別貢献利益ランキング|Contribution margin by product
商品別 貢献利益|Contribution margin by product
変動費控除後・固定費配賦前（万円）|After variable costs, before fixed-cost allocation (¥10,000)
利益構造|Profit structure
月次管理会計|Monthly management accounting
損益分岐点|Break-even point
変動費率が一定の場合の試算。金利は含みません。|Estimate at a constant variable cost ratio, excluding interest.
商品別採算|Product profitability
固定費・金利は販売数量による配賦|Fixed costs and interest are allocated by sales volume
商品|Product
販売数|Units sold
販売数量|Units sold
売上高|Sales
売上|Sales
貢献利益|Contribution margin
貢献率|Contribution margin %
貢献利益率|Contribution margin %
配賦後利益|Profit after allocation
期末在庫|Closing stock
CSV出力|Export CSV
条件リセット|Reset assumptions
基準月の実績をもとに、価格・数量・費用を変えた場合の会社全体の利益を試算します。元の実績は変更しません。|Use the reporting month to model how changes in price, volume and costs affect company profit. Saved actuals are preserved.
シミュレーション条件|Simulation assumptions
シナリオ|Scenario
単価・数量・費用の増減率を指定します。固定費と金利は会社全体に適用。1円・1個単位で四捨五入します。|Enter percentage changes in price, volume and costs. Fixed costs and interest apply company-wide. Values are rounded to whole yen or units.
対象商品|Product
全商品|All products
現状|Current
慎重|Conservative
成長|Growth
利益をシミュレーション|Simulate profit
基準実績|Baseline actuals
変更後|Scenario
現状と変更後の比較|Baseline vs scenario
売上・貢献利益・税引前利益シミュレーション比較|Scenario comparison of sales, contribution margin and profit before tax
指標|Metric
増減|Change
商品別の影響|Impact by product
貢献利益増減|Contribution margin change
供給不足数|Supply shortfall
将来の生産追加は仮定していません。数量増加は需要の仮定であり、販売や利益の実現を保証するものではありません。|The simulation assumes no additional production. Higher volume represents demand assumptions and may not translate into sales or profit.
経営者向けのA4縦1枚。重要指標と判断材料を集約します。|A one-page A4 portrait report for management, with key metrics and decision inputs.
A4 PDF出力|Download A4 PDF
印刷・PDF|Print / PDF
12か月CSV|12-month CSV
月次損益・前月比較|Monthly profit and prior-month comparison
前月比|Month over month
直近6か月・万円|Last 6 months (¥10,000)
直近6か月の売上高と貢献利益の推移|Sales and contribution margin over the last six months
収益構造・損益分岐点|Profit structure and break-even
当月|Current month
商品別採算・注目商品|Product profitability and highlights
経営判断のポイント|Management considerations
分析明細|Analysis details
画面閲覧用・A4レポートの印刷対象外|Screen details, excluded from the A4 report
製造原価の内訳|Manufacturing cost breakdown
販売分製造原価の内訳|Manufacturing cost of units sold
項目（販売分）|Item (units sold)
全商品の採算|Profitability of all products
直近12か月の月次推移|Last 12 months by month
営業利益|Operating profit
税引前利益|Profit before tax
商品登録・変更|Add or edit products
初期在庫は登録済みの全月次データより前の在庫数量です。|Opening inventory is the quantity held before the earliest monthly record.
初期在庫|Opening inventory
初期在庫数|Opening inventory
商品コード|Product code
商品名|Product name
商品一覧|Product list
一覧や入力で商品を区別する短い英数字です。|A short alphanumeric identifier for this product.
商品一覧やレポートに表示する名前です。|The name displayed in lists and reports.
登録した月次データより前に持っていた個数です.|Units held before the first recorded month.
クリア|Clear
生産・販売実績|Production and sales actuals
対象年月の商品ごとに入力します。同じ商品・年月を保存すると内容が更新されます。原価欄は1個あたりの円額です。固定費や金利は「月次経費」で入力します。|Enter actuals by product and month. Saving the same product and month updates its record. Costs are in yen per unit. Enter fixed expenses and interest under Monthly expenses.
年月|Month
登録済みの商品から入力対象を選びます。|Select a registered product.
生産数量|Units produced
この月に作った個数です。|Number of units produced this month.
この月に売れた個数です。|Number of units sold this month.
平均販売単価（円）|Average unit selling price (¥)
値引き後の実績を含む、1個あたりの平均販売価格です。|Average selling price per unit after discounts.
原材料費（円/個）|Raw materials (¥/unit)
資材・包装費（円/個）|Supplies and packaging (¥/unit)
労務費（円/個）|Labor (¥/unit)
製造経費（円/個）|Manufacturing overhead (¥/unit)
外注費（円/個）|Outsourcing (¥/unit)
変動販売費（円/個）|Variable selling costs (¥/unit)
あん、もち米、砂糖など、商品1個を作る材料の費用です。|Ingredient or material cost per unit.
箱、袋、包装紙など、商品1個あたりの費用です。|Cost of boxes, bags and packaging per unit.
製造作業の費用を商品1個あたりに割り当てます。|Manufacturing labor cost allocated per unit.
光熱費など製造費用を商品1個あたりに割り当てます。|Manufacturing overhead such as utilities, allocated per unit.
製造工程を外部に依頼した場合の1個あたり費用です。|Outsourced manufacturing cost per unit.
配達料や販売手数料など、販売数に応じて増える費用です。|Costs that vary with sales volume, such as delivery and commissions.
月次実績を保存|Save monthly actuals
新規入力|New entry
登録済み実績|Saved actuals
月次経費の登録・変更|Add or edit monthly expenses
固定販売管理費と支払金利を入力します。商品単価に含めた費用は重ねて入力しません。|Enter fixed selling and administrative costs and interest. Exclude costs already included in product unit costs.
固定販売管理費（円）|Fixed SG&A (¥)
支払金利（円）|Interest expense (¥)
経費を保存|Save expenses
登録済みの月次経費|Saved monthly expenses
対象月の在庫数量|Inventory for selected month
在庫調整の登録・変更|Add or edit an inventory adjustment
棚卸差異などを増減数で入力します。月末在庫と翌月以降の繰越数量に反映されます。|Enter stock discrepancies as positive or negative adjustments. They affect closing stock and quantities carried forward.
増減数（個）|Adjustment (units)
理由|Reason
在庫調整を保存|Save inventory adjustment
在庫調整履歴|Inventory adjustment history
生産数|Units produced
販売単価|Unit selling price
製造単価|Unit manufacturing cost
月初在庫|Opening stock
月末在庫|Closing stock
調整数|Stock adjustment
増減数|Adjustment
検索|Search
開始月|From month
終了月|To month
在庫状況|Stock status
すべて|All
在庫あり|In stock
在庫なし|Out of stock
絞り込み解除|Clear filters
操作|Actions
編集|Edit
削除|Delete
保存しました|Saved
削除しました|Deleted
該当する登録がありません|No matching records
商品を選択|Select a product
商品がありません|No products
対象月の生産・販売実績がありません|No production or sales actuals for this month
個販売|units sold
税引前利益（試算）|Estimated profit before tax
営業利益（試算）|Estimated operating profit
固定費控除後|After fixed costs
月次経費未入力|Monthly expenses missing
利益率|Profit margin
販売分 製造原価|Manufacturing cost of units sold
販売分製造原価|Manufacturing cost of units sold
変動販売費|Variable selling costs
固定販売管理費|Fixed SG&A
未入力|Not entered
支払金利|Interest expense
実績売上|Actual sales
分岐点との差額|Difference from break-even
計算には正の貢献利益と月次経費が必要です。|A positive contribution margin and monthly expenses are required.
損益分岐点を上回っています。|Above break-even.
損益分岐点を下回っています。|Below break-even.
営業損益ベース。金融費用を含みません。|Based on operating profit, excluding interest.
売上から販売分の製造原価と変動販売費を引いた利益。固定費を払う前の商品ごとの稼ぐ力です。|Sales less manufacturing costs for units sold and variable selling costs, before fixed costs.
売上と費用がちょうど同じになり、利益がゼロになる売上額です。|Sales at which revenue equals costs.
貢献利益は売上から商品ごとの変動費を引いた額です。配賦後利益は固定費と金利を販売数で割り振って引いた試算です。会計上の純利益や在庫金額ではありません。|Contribution margin is sales less each product's variable costs. Profit after allocation deducts fixed costs and interest allocated by sales volume. These figures do not represent book net income or inventory value.
販売数×平均販売単価|Units sold × average selling price
月次経費未入力の月は営業利益を表示しません。|Operating profit is available once monthly expenses are recorded.
管理会計・標準単価方式／未入力は「—」／固定費配賦後の赤字だけで製造中止を判断しないこと。正式な決算書・資金繰り表ではありません。注目商品は貢献利益上位3件・下位2件（重複除外）。|Management estimates at standard unit costs. A dash indicates missing inputs. Review more than allocated profit before discontinuing production. Highlights show the three highest and two lowest contribution margins, without duplicates.
GenkaFlow v0.3.0 · 製造業向け統合経営管理システム|GenkaFlow v0.3.0 · Management system for manufacturers
単位：万円|Unit: ¥10,000
円|¥
（円）|(¥)
千円|¥1,000
万円|¥10,000
月|month
年|year
月次|Monthly
四半期|Quarterly
年次|Annual
比較不可|Not comparable
実績データがありません|No actuals
表示するデータがありません|No data to display
製造原価単価|Unit manufacturing cost
変動販売費単価|Unit variable selling cost
原材料費|Raw materials
資材・包装費|Supplies and packaging
直接労務費|Direct labor
製造経費|Manufacturing overhead
外注費|Outsourcing
登録済み実績に基づく管理会計レポート|Management report based on saved actuals
生産・販売実績が未入力です。収益指標は算定できません。|Enter production and sales actuals to calculate profit metrics.
月次経費が未入力です。利益・損益分岐点は未算定です。|Enter monthly expenses to calculate profit and break-even.
商品変動費控除後|After product variable costs
損益分岐点余裕率|Margin of safety
分岐点|Break-even
営業利益ベース|Operating profit basis
固定費|Fixed costs
営業損益分岐点|Operating break-even
販売数量（個）|Units sold
営業利益試算|Estimated operating profit
税引前利益試算|Estimated profit before tax
商品実績なし|No product actuals
実績・月次経費の入力を確認し、未入力を解消してから採算を判断する。|Complete missing actuals and monthly expenses before assessing profitability.
前月実績がないため、次月以降に売上・利益の推移を確認する。|Prior-month actuals are unavailable. Review the trend from next month.
売上が前月比減少。販売数量と販売単価の変化を確認する。|Sales fell month over month. Review volume and prices.
売上が前月比増加。貢献利益と固定費の変化も併せて確認する。|Sales rose month over month. Review contribution margin and fixed costs as well.
売上は前月と同額。原価率・固定費の変化を確認する。|Sales were flat. Review the cost ratio and fixed costs.
貢献利益が正でない、または売上がゼロのため、損益分岐点を算定できない。|Break-even requires positive contribution margin and sales.
売上が営業損益分岐点を下回っている。単価・変動費・固定費の改善案を試算する。|Sales are below break-even. Model changes to pricing, variable costs and fixed costs.
売上は営業損益分岐点以上。需要減や原価上昇時の余裕を試算する。|Sales are at or above break-even. Model lower demand or higher costs.
登録された商品に貢献利益の赤字はない。配賦後利益と販売構成を併せて確認する。|All listed products have nonnegative contribution margin. Review allocated profit and sales mix.
変更後 売上|Scenario sales
変更後 税引前利益|Scenario profit before tax
変更後 営業損益分岐点|Scenario operating break-even
変更後 税引前利益率|Scenario pre-tax margin
基準比|Vs baseline
基準|Baseline
基準月実績が必要|Baseline actuals required
月次経費が必要|Monthly expenses required
基準月の実績と月次経費を入力してください|Enter actuals and expenses for the baseline month
基準月のデータが必要です|Baseline month data is required
基準月の生産・販売実績と月次経費を登録してください。|Save production and sales actuals and expenses for the baseline month.
試算結果なし|No simulation result
商品・合計|Product / total
A4概要を印刷|Print A4 summary
合計|Total
貢献利益 最大|Highest contribution margin
生産・販売実績の登録後に表示します。|Available after production and sales actuals are recorded.
データがありません|No data
会社設定を保存|Save company settings
全社実績の入力・確定・訂正|Enter, finalize or correct company actuals
出典|Source
期末月|Period end
変動費|Variable costs
売上比|By sales value
販売数量比|By sales volume
実績分析|Actuals analysis
実績（未確定を含む）・円 ／ 決算年表示。— は欠損または算出不能。収録月数が不足する期間は合算しません。|Actuals, including unfinalized entries, in yen by fiscal year. A dash indicates missing or unavailable figures. Partial periods are not totaled.
本人確認を許可|Allow self-verification
現行事業別の配賦試算（再編前とは比較不可）|Allocation by current business segment
登録・更新|Save or update
確定／理由を付けて解除|Finalize or reopen with a reason
解除理由|Reason for reopening
警告基準（売上増減・安全余裕率 %、限界利益率低下 pt）|Warning thresholds (sales change and margin of safety %, contribution margin drop in points)
配賦試算|Allocation estimate
事業|Business segment
限界利益|Contribution margin
配賦前利益|Profit before allocation
共通費|Shared costs
期間|Period
率%|Rate %
分岐点売上|Break-even sales
余裕%|Margin of safety %
長期実績・直近順|Long-term actuals · latest first
四半期実績・直近順|Quarterly actuals · latest first
月次実績・直近順|Monthly actuals · latest first
前月比%|Month-over-month change %
警告|Warning
再編前の事業 → 現行区分|Previous segment → current segment
対応を保存|Save mapping
商品別・前月比（円）|Monthly change by product (¥)
登録時事業|Original segment
比較区分|Comparison group
数量要因|Volume effect
単価要因|Price effect
売上差|Sales difference
変動費影響|Variable cost effect
限界利益差|Contribution margin difference
事業別・前月比（比較可能な継続商品のみ）|Monthly change by segment (comparable continuing products)
区分|Category
変更履歴|Change history
日時|Date and time
操作者|User
内容|Details
保存済み予測|Saved forecast
全社投資予算（円）|Company investment budget (¥)
判断・見直しを追記|Add a decision or review
投資候補と全社予算|Investment candidates and company budget
提案の採否|Suggestion outcome
方針|Decision
次回見直し|Next review
研究開発・投資・撤退判断|R&D, investment and exit decisions
経営予測の標準ケースに基づく試算（円）。予測期間を揃えて比較してください。最終判断は経営者が行います。|Estimates in yen from the base forecast. Compare equal forecast periods. Management makes the final decision.
検討|Consider
継続|Continue
縮小|Scale back
中断|Pause
撤退|Exit
転用|Repurpose
保留|Pending
採用|Accept
不採用|Decline
継続・再検討・中止基準（費用・期限・採算・資金）|Criteria for continuing, reviewing or stopping (cost, time, profit and funding)
技術目標・実現性|Technical goals and feasibility
市場ニーズ・支払意思・競合|Market need, willingness to pay and competition
リスク|Risks
誰に|Beneficiaries
どんな社会的価値を提供するか|Expected social value
根拠・実績|Evidence and results
商品・材料・端材・副産物・技術・ノウハウ|Products, materials, scrap, byproducts, technology and know-how
転用可能性|Potential for reuse
判断理由・仮説|Rationale and assumptions
結果・原因（任意）|Outcome and causes (optional)
教訓（任意）|Lessons learned (optional)
履歴に追記|Add to history
悲観|Downside
標準|Base case
楽観|Upside
見送り|No investment
必要額|Required funding
予算超過|Over budget
残額|Remaining budget
投資候補・標準予測|Investment candidates · base forecast
案件|Project
累計利益|Cumulative profit
回収年|Payback year
最低現金|Minimum cash
社会的価値|Social value
先に経営予測で案件を保存してください。|Save a project forecast first.
他案件の結果と教訓が蓄積されると類似事例を表示します。|Similar cases appear once other projects have recorded outcomes and lessons.
提案・採否|Suggestion and decision
なし|None
判断記録|Decision history
予測条件（新規は架空の例）|Forecast assumptions (fictional defaults for new entries)
保存履歴|Saved versions
経営予測・資金繰り|Forecasts and cash flow
年次試算・円。設備は期首一括支払。研究費は初年度から費用処理。元本返済は現金のみ減額。税・減価償却・運転資金の増減を除外した試算で、安全性を保証しません。|Annual estimates in yen. Equipment is paid upfront; R&D is expensed from year one. Principal repayments reduce cash only. Tax, depreciation and working-capital changes are excluded.
案件名|Project name
架空・新製品|Sample new product
根拠・仮説|Evidence and assumptions
架空の条件|Fictional assumptions
開始年|Start year
予測年数|Forecast years
初年度販売数|First-year units sold
自然増減率 %|Organic growth %
単位変動費|Variable cost per unit
年間給与|Annual payroll
年間設備維持費|Annual equipment maintenance
その他年間固定費|Other annual fixed costs
年間元本返済|Annual principal repayment
期首現金|Opening cash
最低手元資金|Minimum cash reserve
総投資予算|Total investment budget
初期設備投資|Initial equipment investment
年間研究費|Annual R&D expense
研究年数|R&D years
効果開始・年目|First year of impact
悲観 数量効果 %|Downside volume impact %
標準 数量効果 %|Base volume impact %
楽観 数量効果 %|Upside volume impact %
4シナリオを新規保存|Save four new scenarios
予測|Forecast
回収年数|Years to payback
設備投資上限|Equipment investment limit
期末現金差（対見送り）|Closing cash difference vs no investment
資金不足|Cash shortfall
年末現金（円）|Year-end cash (¥)
利益試算|Estimated profit
年末現金|Year-end cash
対見送り差|Difference vs no investment
コード・ログイン名は登録後固定です。使用を終了する場合は「有効」を外して保存してください。|Codes and usernames are fixed after registration. To retire an entry, clear Active and save.
全社管理者|Administrator
入力者|Editor
閲覧者|Viewer
検証者|Reviewer
新規登録|Add new
コード（英大文字・数字・_）|Code (capital letters, digits and underscores)
名称|Name
有効|Active
会社|Company
決算月|Fiscal year-end month
創業日|Founding date
ユーザー|Users
所属|Company
権限|Role
新パスワード|New password
事業セグメント|Business segments
適用開始|Effective from
適用終了|Effective through
商品と事業の対応|Product-to-segment mapping
事業を選択|Select a segment
（無効）|(inactive)
認証が必要です|Sign-in required
会社へのアクセス不可|Company access denied
閲覧専用|Read-only access
確定済みです|This period has been finalized
権限または入力内容を確認してください|Check your permissions or input
通信エラー|Request failed
`.trim().split("\n").map(line => line.split("|")));

  function text(message) {
    if (current !== "en" || typeof message !== "string") return message;
    const normalized = message.trim().replace(/\s+/g, " ");
    const suffix = normalized.match(/ [ⓘ▲▼]$/)?.[0] || "";
    const lookup = suffix ? normalized.slice(0, -suffix.length) : normalized;
    let translated = english.get(lookup);
    if (!translated && lookup.startsWith("/ ")) {
      const part = english.get(lookup.slice(2));
      if (part) translated = "/ " + part;
    }
    if (!translated && (lookup.startsWith("GenkaFlow | ") || lookup.endsWith(" | GenkaFlow"))) {
      const parts = lookup.split(" | ");
      translated = parts.map(part => english.get(part) || part).join(" | ");
    }
    if (!translated) {
      const number = lookup.match(/^([\d,./%+ -]+)\s*(件|個販売|円)$/);
      if (number) translated = number[1].trim() + " " + (english.get(number[2]) || "records");
    }
    if (!translated) {
      const metric = lookup.match(/^(前月比|基準比|貢献利益率|利益率|分岐点)\s+(.+)$/);
      if (metric) translated = english.get(metric[1]) + " " + text(metric[2]);
    }
    if (!translated) return message;
    return (message.match(/^\s*/)?.[0] || "") + translated + suffix + (message.match(/\s*$/)?.[0] || "");
  }

  if (current === "en") {
    const attributes = ["title", "aria-label", "placeholder"];
    const skipped = "script, style, [translate=no]";
    function render(node) {
      if (node.nodeType === Node.TEXT_NODE) {
        if (!node.parentElement?.closest(skipped)) {
          const translated = text(node.data);
          if (translated !== node.data) node.data = translated;
        }
      } else if (node instanceof HTMLElement && !node.closest(skipped)) {
        for (const name of attributes) {
          const original = node.getAttribute(name);
          const translated = text(original);
          if (original !== translated) node.setAttribute(name, translated);
        }
        for (const child of node.childNodes) render(child);
      }
    }
    render(document.documentElement);
    new MutationObserver(records => {
      for (const record of records) {
        if (record.type === "childList") record.addedNodes.forEach(render);
        else render(record.target);
      }
    }).observe(document.documentElement, {
      childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: attributes,
    });
  }

  function save(language) {
    if (language !== "ja" && language !== "en") return;
    document.cookie = `${cookie}=${language}; Max-Age=31536000; Path=/; SameSite=Lax`;
    location.reload();
  }

  return { current, text, save };
})();
