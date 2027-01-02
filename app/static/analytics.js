"use strict";
(() => {
  const el=id=>document.getElementById(id);
  const colors={blue:"#205eb8",green:"#07856c",red:"#c43b35",gray:"#8b9db4",grid:"#dce5f0",text:"#455c75",dark:"#172b42"};
  let current=null, hist=[], active="dashboard", scenario=null, requestCounter=0, timer=null;
  const controls=[
    ["price_change","販売単価"],["quantity_change","販売数量"],["cost_change","製造原価単価"],
    ["variable_change","変動販売費単価"],["fixed_change","固定販売管理費"],["interest_change","支払金利"]
  ];
  const pctSigned=n=>n===null||n===undefined?"—":(n>0?"+":"")+fmt(n)+"%";
  const signed=n=>n===null||n===undefined?"—":(n>0?"+":"")+fmt(n);
  const valid=x=>typeof x==="number"&&Number.isFinite(x);
  const lastDiff=(a,b)=>valid(a)&&valid(b)?a-b:null;
  const moneyDelta=(now,prev)=>valid(now)&&valid(prev)?signed(now-prev)+" 円":"比較不可";
  function metricBox(label,v,sub,cls=""){return '<div class="metric"><small>'+esc(label)+'</small><strong class="'+cls+'">'+esc(v)+'</strong><p>'+esc(sub)+'</p></div>'}
  function sumLine(label,value,klass=""){return '<div class="summary-line '+klass+'"><span>'+esc(label)+'</span><strong>'+esc(value)+'</strong></div>'}
  function boxCell(v,cls=""){return '<td class="num '+cls+'">'+esc(v)+'</td>'}
  function basis(n){return n===null||n===undefined?"—":fmt(n)}
  function canvas(id){
    const c=el(id),w=c.clientWidth,h=c.clientHeight;if(w<20||h<20)return null;
    const dpr=Math.min(window.devicePixelRatio||1,2);
    c.width=Math.round(w*dpr);c.height=Math.round(h*dpr);
    const ctx=c.getContext("2d");if(!ctx)return null;
    ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
    ctx.font='11px Arial, "Yu Gothic", Meiryo, sans-serif';
    ctx.lineWidth=1;return {ctx,w,h};
  }
  function emptyChart(id,message){
    const g=canvas(id);if(!g)return;
    g.ctx.fillStyle=colors.text;g.ctx.textAlign="center";g.ctx.fillText(message,g.w/2,g.h/2);
  }
  function stepSize(v){
    if(v<=0)return 1;
    const pow=Math.pow(10,Math.floor(Math.log10(v))), f=v/pow;
    return (f<=1?1:f<=2?2:f<=5?5:10)*pow;
  }
  function barChart(id,labels,series,opts={}){
    const g=canvas(id);if(!g)return;
    const {ctx,w,h}=g;
    const nums=series.flatMap(s=>s.vals.filter(valid).map(x=>x/10000));
    if(!nums.length){emptyChart(id,"実績データがありません");return}
    let lo=Math.min(0,...nums),hi=Math.max(0,...nums);
    if(lo===hi)hi=1;
    const step=stepSize((hi-lo)/4);
    lo=Math.floor(lo/step)*step;hi=Math.ceil(hi/step)*step;
    if(hi<=lo)hi=lo+step;
    const axisFormat=x=>new Intl.NumberFormat("ja-JP",{maximumFractionDigits:3}).format(x);
    const digits=Math.max(ctx.measureText(axisFormat(lo)).width,ctx.measureText(axisFormat(hi)).width);
    const left=Math.max(40,digits+10),right=9,top=10,bottom=h-24,plot=Math.max(1,w-left-right);
    const y=n=>top+(hi-n)/(hi-lo)*(bottom-top);
    ctx.textAlign="right";ctx.textBaseline="middle";ctx.strokeStyle=colors.grid;ctx.fillStyle=colors.text;
    for(let tick=lo,i=0;tick<=hi+step/20&&i<12;tick+=step,i++){
      const yy=y(tick);ctx.beginPath();ctx.moveTo(left,yy);ctx.lineTo(w-right,yy);ctx.stroke();
      ctx.fillText(axisFormat(Math.abs(tick)<step/100?0:tick),left-7,yy);
    }
    const gap=plot/Math.max(labels.length,1),width=Math.min(opts.wide?42:30,gap*.74/series.length);
    series.forEach((s,k)=>s.vals.forEach((v,i)=>{
      if(!valid(v))return;
      const x=left+gap*(i+.5)+(k-(series.length-1)/2)*width-width/2,yy=y(v/10000),zero=y(0);
      ctx.fillStyle=v<0?colors.red:s.color;
      if(v===0){ctx.fillRect(x,zero-1,Math.max(2,width-2),2);return}
      ctx.fillRect(x,Math.min(yy,zero),Math.max(2,width-2),Math.max(1,Math.abs(yy-zero)));
    }));
    ctx.textAlign="center";ctx.textBaseline="top";ctx.fillStyle=colors.text;
    labels.forEach((label,i)=>{if(gap>=28||i%2===0||i===labels.length-1)ctx.fillText(label,left+gap*(i+.5),bottom+6,Math.max(25,gap*1.4))});
  }
  function lineChart(id,labels,series){
    const g=canvas(id);if(!g)return;
    const {ctx,w,h}=g;
    const nums=series.flatMap(s=>s.vals.filter(valid).map(x=>x/10000));
    if(!nums.length){emptyChart(id,"実績データがありません");return}
    let lo=Math.min(0,...nums),hi=Math.max(0,...nums);if(hi===lo)hi=1;
    const step=stepSize((hi-lo)/4);lo=Math.floor(lo/step)*step;hi=Math.ceil(hi/step)*step;
    const left=48,right=12,top=12,bottom=h-27,plot=Math.max(1,w-left-right);
    const y=n=>top+(hi-n)/(hi-lo)*(bottom-top),x=i=>left+(labels.length<2?plot/2:plot*i/(labels.length-1));
    ctx.textAlign="right";ctx.textBaseline="middle";ctx.fillStyle=colors.text;ctx.strokeStyle=colors.grid;
    for(let tick=lo,i=0;tick<=hi+step/20&&i<12;tick+=step,i++){const yy=y(tick);ctx.beginPath();ctx.moveTo(left,yy);ctx.lineTo(w-right,yy);ctx.stroke();ctx.fillText(fmt(Math.round(tick*100)/100),left-6,yy)}
    series.forEach(s=>{ctx.strokeStyle=s.color;ctx.fillStyle=s.color;ctx.lineWidth=2;ctx.beginPath();let begun=false;s.vals.forEach((v,i)=>{if(!valid(v))return;const px=x(i),py=y(v/10000);if(!begun){ctx.moveTo(px,py);begun=true}else ctx.lineTo(px,py)});ctx.stroke();s.vals.forEach((v,i)=>{if(!valid(v))return;ctx.beginPath();ctx.arc(x(i),y(v/10000),2.5,0,Math.PI*2);ctx.fill()})});
    ctx.fillStyle=colors.text;ctx.textAlign="center";ctx.textBaseline="top";labels.forEach((label,i)=>{if(labels.length<=12||i%2===0||i===labels.length-1)ctx.fillText(label,x(i),bottom+6)});
  }
  function shorten(ctx,s,max){
    const a=Array.from(String(s));while(a.length>1&&ctx.measureText(a.join("")+"…").width>max)a.pop();
    return a.join("")===String(s)?String(s):a.join("")+"…";
  }
  function horizontal(id,rows,labelKey,valueKey){
    const g=canvas(id);if(!g)return;
    const {ctx,w,h}=g;
    if(!rows.length){emptyChart(id,"表示するデータがありません");return}
    const left=Math.min(110,w*.33),right=62,top=8,rowHeight=(h-top*2)/rows.length;
    const max=Math.max(0,...rows.map(r=>r[valueKey])),min=Math.min(0,...rows.map(r=>r[valueKey]));
    const span=max-min||1, plot=Math.max(10,w-left-right),zero=left+(-min/span)*plot;
    ctx.strokeStyle=colors.grid;ctx.beginPath();ctx.moveTo(zero,top);ctx.lineTo(zero,h-top);ctx.stroke();
    ctx.textBaseline="middle";
    rows.forEach((r,i)=>{
      const v=r[valueKey],cy=top+rowHeight*(i+.5),x=left+((v-min)/span)*plot;
      ctx.textAlign="left";ctx.fillStyle=colors.dark;ctx.fillText(shorten(ctx,r[labelKey],left-8),0,cy);
      ctx.fillStyle=v<0?colors.red:colors.blue;
      ctx.fillRect(Math.min(zero,x),cy-Math.min(9,rowHeight*.3),Math.max(1,Math.abs(x-zero)),Math.min(18,rowHeight*.6));
      ctx.textAlign="right";ctx.fillStyle=v<0?colors.red:colors.text;ctx.fillText(fmt(Math.round(v/100)/100),w-2,cy);
    });
  }
  function rankRows(rows,top,bottom){
    const ordered=[...rows].sort((a,b)=>b.contribution-a.contribution||a.code.localeCompare(b.code));
    if(ordered.length<=top+bottom)return ordered;
    return [...ordered.slice(0,top),...ordered.slice(-bottom)];
  }
  const monthLabel=p=>String(Number(p.slice(5)))+"月";
  function drawDashboard(){
    if(!current)return;
    const range=el("trend-range").value;
    let points=hist,labels;
    if(range==="annual"){
      const years=new Map();
      hist.forEach(row=>{const year=row.period.slice(0,4);if(!years.has(year))years.set(year,{period:year,sales:0,operating_profit:0,complete:true});const y=years.get(year);y.sales+=row.sales||0;if(valid(row.operating_profit))y.operating_profit+=row.operating_profit;else y.complete=false});
      points=[...years.values()];labels=points.map(x=>x.period+"年");
    }else labels=points.map(x=>monthLabel(x.period));
    lineChart("sales-chart",labels,[{vals:points.map(x=>x.sales),color:colors.blue},{vals:points.map(x=>range==="annual"&&!x.complete?null:x.operating_profit),color:colors.green}]);
    horizontal("ranking-chart",rankRows(current.rows,5,3),"name","contribution");
    const ordered=[...current.rows].sort((a,b)=>b.contribution-a.contribution);
    const neg=ordered.filter(r=>r.contribution<0);
    el("ranking-summary").innerHTML=ordered.length?
      '<div class="rank-tag">貢献利益 最大 <strong>'+esc(ordered[0].name)+'</strong> ／ '+esc(yen(ordered[0].contribution))+'</div>'+
      '<div class="rank-tag">貢献利益赤字 <strong class="'+(neg.length?"negative":"positive")+'">'+neg.length+'商品</strong> ／ 登録 '+ordered.length+'商品</div>':
      '<div class="rank-tag">生産・販売実績の登録後に表示します。</div>';
  }
  const costDefs=[["原材料費","material"],["資材・包装費","packaging"],["直接労務費","labor"],["製造経費","overhead"],["外注費","outsourcing"]];
  function renderReport(){
    if(!current)return;
    const now=hist[hist.length-1]||{},prev=hist[hist.length-2]||{}, t=current.totals;
    const complete=current.rows.length>0&&current.expense_entered;
    el("report-period").textContent=current.period.replace("-","年 ")+"月";
    const state=el("report-state");state.className="inline-status"+(complete?"":" warn");
    state.textContent=complete?"登録済み実績に基づく管理会計レポート":!current.rows.length?"生産・販売実績が未入力です。収益指標は算定できません。":"月次経費が未入力です。利益・損益分岐点は未算定です。";
    const be=now.break_even, safety=valid(be)&&now.sales>0?(now.sales-be)/now.sales*100:null;
    el("report-kpis").innerHTML=[
      metricBox("売上高",yen(now.sales),"前月比 "+moneyDelta(now.sales,prev.sales)),
      metricBox("税引前利益（試算）",yen(now.pretax_estimate),"前月比 "+moneyDelta(now.pretax_estimate,prev.pretax_estimate),sign(now.pretax_estimate)),
      metricBox("貢献利益率",pct(now.contribution_rate),"商品変動費控除後"),
      metricBox("損益分岐点余裕率",valid(safety)?pct(Math.round(safety*10)/10):"—",valid(be)?"分岐点 "+yen(be):"営業利益ベース",sign(safety))
    ].join("");
    el("report-cost-summary").innerHTML=sumLine("売上高",yen(now.sales))+sumLine("販売分製造原価",yen(now.cost))+sumLine("変動販売費",yen(now.variable_sales_total))+sumLine("貢献利益",yen(now.contribution))+sumLine("固定費",yen(now.fixed_sga))+sumLine("営業損益分岐点",yen(be),"bold");
    const fields=[["売上高","sales"],["販売数量（個）","sold"],["貢献利益","contribution"],["固定販売管理費","fixed_sga"],["営業利益試算","operating_profit"],["支払金利","interest"],["税引前利益試算","pretax_estimate"]];
    el("report-comparison").innerHTML=fields.map(([label,k])=>'<tr><td>'+esc(label)+'</td>'+boxCell(basis(prev[k]))+boxCell(basis(now[k]))+boxCell(signed(lastDiff(now[k],prev[k])))+'</tr>').join("");
    function itemTable(rows,n=5){return rows.map(r=>'<tr><td title="'+esc(r.name)+'">'+esc(r.name)+'</td>'+boxCell(fmt(r.sales))+boxCell(fmt(r.contribution),sign(r.contribution))+boxCell(pct(r.contribution_rate))+boxCell(current.expense_entered?fmt(r.allocated_profit):"—",sign(r.allocated_profit))+'</tr>').join("")||rowEmpty(n,"商品実績なし")}
    el("report-items").innerHTML=itemTable(rankRows(current.rows,3,2));
    el("report-all-items").innerHTML=itemTable([...current.rows].sort((a,b)=>b.contribution-a.contribution));
    const costRows=costDefs.map(([name,key])=>({name,value:current.rows.reduce((a,r)=>a+r.sold*r[key],0)}));
    el("report-costs").innerHTML=costRows.map(r=>'<tr><td>'+esc(r.name)+'</td>'+boxCell(current.rows.length?fmt(r.value):"—")+'</tr>').join("")+'<tr class="total"><td>合計</td>'+boxCell(current.rows.length?fmt(t.cost):"—")+'</tr>';
    el("report-trend").innerHTML=hist.map(r=>'<tr><td>'+esc(r.period)+'</td>'+boxCell(basis(r.sales))+boxCell(basis(r.contribution))+boxCell(basis(r.operating_profit),sign(r.operating_profit))+boxCell(basis(r.pretax_estimate),sign(r.pretax_estimate))+'</tr>').join("");
    const findings=[];
    if(!complete)findings.push("実績・月次経費の入力を確認し、未入力を解消してから採算を判断する。");
    else{
      const d=lastDiff(now.sales,prev.sales);
      findings.push(d===null?"前月実績がないため、次月以降に売上・利益の推移を確認する。":d<0?"売上が前月比減少。販売数量と販売単価の変化を確認する。":d>0?"売上が前月比増加。貢献利益と固定費の変化も併せて確認する。":"売上は前月と同額。原価率・固定費の変化を確認する。");
      findings.push(!valid(be)?"貢献利益が正でない、または売上がゼロのため、損益分岐点を算定できない。":safety<0?"売上が営業損益分岐点を下回っている。単価・変動費・固定費の改善案を試算する。":"売上は営業損益分岐点以上。需要減や原価上昇時の余裕を試算する。");
    }
    const negatives=current.rows.filter(r=>r.contribution<0);
    if(current.rows.length)findings.push(negatives.length?"貢献利益が赤字の商品は"+negatives.length+"件。価格・製造原価・変動販売費を見直す。":"登録された商品に貢献利益の赤字はない。配賦後利益と販売構成を併せて確認する。");
    el("report-findings").innerHTML=findings.slice(0,3).map(x=>'<li>'+esc(x)+'</li>').join("");
    el("trend-export").href=scoped("/api/trend/export?period="+encodeURIComponent(current.period)+"&months=12");
    el("report-pdf").href=scoped("/api/report/pdf?period="+encodeURIComponent(current.period));
    const six=hist.slice(-6);
    barChart("report-chart",six.map(x=>monthLabel(x.period)),[{vals:six.map(x=>x.sales),color:colors.blue},{vals:six.map(x=>x.contribution),color:colors.green}],{wide:true});
    horizontal("cost-chart",current.rows.length?costRows:[],"name","value");
  }
  const pieColors=["#205eb8","#087e6e","#b2641d","#6d4fc4","#b94c6e","#067697","#68673f","#65758a"];
  const costLabels={cost:"販売分製造原価",variable_sales_total:"変動販売費",fixed_sga:"固定販売管理費",interest:"支払金利"};
  function renderBreakdown(kind,entries,empty){
    const sorted=[...entries].sort((a,b)=>b.amount-a.amount);
    const positive=sorted.filter(row=>row.amount>0);
    const slices=positive.slice(0,7);
    const other=positive.slice(7);
    if(other.length)slices.push({name:"その他",amount:other.reduce((sum,row)=>sum+row.amount,0)});
    el("sim-"+kind+"-top").textContent=positive.length?
      "最大："+positive[0].name+" "+yen(positive[0].amount)+"（"+pct(positive[0].share)+"）"+(other.length?" ・円グラフの8件目以降はその他":""):empty;
    el("sim-"+kind+"-breakdown").innerHTML=sorted.map(row=>{
      const index=positive.indexOf(row);
      const swatch=index<0?"":'<span class="sim-swatch sim-slice-'+Math.min(index,7)+'" aria-hidden="true"></span>';
      return '<tr><td>'+swatch+esc(row.name)+'</td>'+boxCell(fmt(row.amount),sign(row.amount))+boxCell(pct(row.share))+'</tr>';
    }).join("")||rowEmpty(3,"試算結果なし");
    const id="sim-"+kind+"-pie";
    if(!slices.length){emptyChart(id,empty);return;}
    const graph=canvas(id); if(!graph)return;
    const {ctx,w,h}=graph,total=slices.reduce((sum,row)=>sum+row.amount,0);
    const radius=Math.min(w,h)/2-12;
    let start=-Math.PI/2;
    slices.forEach(({amount},i)=>{
      const end=start+amount/total*Math.PI*2;
      ctx.beginPath();ctx.moveTo(w/2,h/2);ctx.arc(w/2,h/2,radius,start,end);ctx.closePath();
      ctx.fillStyle=pieColors[i];ctx.fill();
      if(slices.length>1){ctx.strokeStyle="#fff";ctx.lineWidth=2;ctx.stroke();}
      start=end;
    });
  }
  function renderSimulationBreakdown(result){
    const rows=el("sim-group").value==="segments"?result?.segments:result?.rows;
    renderBreakdown("contribution",(rows??[]).map(row=>({
      name:row.name??"未分類",amount:row.contribution,share:row.positive_share
    })),result?"プラスの貢献利益がありません":"試算結果なし");
    renderBreakdown("cost",(result?.cost_breakdown??[]).map(row=>({
      ...row,name:costLabels[row.key]
    })),result?"費用がありません":"試算結果なし");
  }
  el("sim-group").addEventListener("change",()=>renderSimulationBreakdown(scenario));
  function renderScenario(res){
    const t=res?.scenario,b=res?.base,d=res?.delta;
    const ok=!!res;
    renderSimulationBreakdown(res);
    el("sim-kpis").innerHTML=[
      metricBox("変更後 売上",yen(t?.sales),ok?"基準比 "+signed(d.sales)+" 円":"基準月実績が必要"),
      metricBox("変更後 税引前利益",yen(t?.pretax_estimate),ok?"基準比 "+signed(d.pretax_estimate)+" 円":"月次経費が必要",sign(t?.pretax_estimate)),
      metricBox("変更後 営業損益分岐点",yen(t?.break_even),ok?"基準 "+yen(b.break_even):"—"),
      metricBox("変更後 税引前利益率",pct(t?.profit_rate),ok?"基準 "+pct(b.profit_rate):"—",sign(t?.profit_rate))
    ].join("");
    const defs=[["売上高","sales"],["販売数量（個）","sold"],["販売分製造原価","cost"],["変動販売費","variable_sales_total"],["貢献利益","contribution"],["固定販売管理費","fixed_sga"],["営業利益","operating_profit"],["支払金利","interest"],["税引前利益","pretax_estimate"],["営業損益分岐点","break_even"]];
    el("sim-comparison").innerHTML=ok?defs.map(([label,k])=>'<tr><td>'+esc(label)+'</td>'+boxCell(basis(b[k]))+boxCell(basis(t[k]))+boxCell(signed(d[k]))+boxCell(pct(res.sales_percent[k]))+'</tr>').join(""):rowEmpty(5,"基準月の実績と月次経費を入力してください");
    el("sim-items").innerHTML=ok?res.rows.map(r=>'<tr><td>'+esc(r.name)+'</td>'+boxCell(fmt(r.sold))+boxCell(fmt(r.contribution),sign(r.contribution))+boxCell(pct(r.contribution_rate))+boxCell(signed(r.contribution_delta),sign(r.contribution_delta))+boxCell(fmt(r.supply_shortfall),r.supply_shortfall?"negative":"")+'</tr>').join(""):rowEmpty(6,"試算結果なし");
    const short=ok?res.rows.filter(r=>r.supply_shortfall>0):[];
    el("sim-warnings").innerHTML=short.length?'<div class="sim-warn">供給不足：'+short.length+'商品・合計'+fmt(short.reduce((a,r)=>a+r.supply_shortfall,0))+'個。追加生産・在庫手配の検討が必要です。</div>':"";
    if(ok)barChart("sim-chart",["売上","貢献利益","税引前利益"],[{vals:[b.sales,b.contribution,b.pretax_estimate],color:colors.gray},{vals:[t.sales,t.contribution,t.pretax_estimate],color:colors.blue}],{wide:true});
    else emptyChart("sim-chart","基準月のデータが必要です");
  }
  const scope=el("sim-scope"), year=el("simulation-year"), simCode=el("sim-code");
  function setSimulationProducts(rows,selected=""){
    simCode.replaceChildren(new Option("全商品",""), ...rows.map(row=>new Option(row.name,row.code)));
    if(rows.some(row=>row.code===selected))simCode.value=selected;
  }
  function syncPeriodControls(){
    const yearly=active==="simulation"&&scope.value==="year";
    el("month-control").hidden=yearly;
    el("year-control").hidden=!yearly;
  }
  function scheduleSimulation(){
    clearTimeout(timer);const turn=++requestCounter;
    const yearly=scope.value==="year";
    const period=yearly?year.value:current?.period;
    if(yearly?!year.validity.valid:(!current?.rows.length||!current.expense_entered)){
      scenario=null;const status=el("sim-status");status.className="inline-status warn";
      status.textContent=yearly?"対象年は1000〜2999年で入力してください。":"基準月の生産・販売実績と月次経費を登録してください。";
      renderScenario(null);return;
    }
    const status=el("sim-status");
    status.className="inline-status";status.textContent=period+(yearly?"年":"")+" の実績を基準に試算中…";
    timer=setTimeout(async()=>{
      const query=new URLSearchParams({period,scope:scope.value,code:simCode.value});
      controls.forEach(([key])=>query.set(key,el("num-"+key).value));
      try{
        const result=await api("simulation?"+query.toString());
        if(turn!==requestCounter)return;
        scenario=result;
        if(yearly){
          setSimulationProducts(result.rows,result.code);
          const included=result.included_months;
          status.className=included.length===12?"inline-status":"inline-status warn";
          status.textContent=result.period+"年（1〜12月）・集計 "+included.length+"/12か月｜"+included.map(p=>Number(p.slice(5))+"月").join("、");
        }else status.textContent=result.period+" の実績を基準に算定。実績は更新されません。";
        renderScenario(result);
      }catch(e){if(turn===requestCounter){scenario=null;status.className="inline-status warn";status.textContent=e.message;renderScenario(null)}}
    },140);
  }
  function setControl(key,value){const n=Math.max(-100,Math.min(100,Math.round(Number(value)||0)));el("num-"+key).value=n;el("range-"+key).value=n;}
  function setup(){
    el("sim-sliders").innerHTML=controls.map(([key,label])=>'<div class="slider-row"><div class="slider-header"><label for="range-'+key+'">'+label+'</label><span class="change-num"><input id="num-'+key+'" aria-label="'+label+'増減率" type="number" min="-100" max="100" step="1" value="0">%</span></div><input id="range-'+key+'" aria-label="'+label+'増減率スライダー" type="range" min="-100" max="100" step="1" value="0"><div class="range-label"><span>−100%</span><span>現状</span><span>＋100%</span></div></div>').join("");
    controls.forEach(([key])=>{
      el("range-"+key).addEventListener("input",e=>{setControl(key,e.target.value);scheduleSimulation()});
      el("num-"+key).addEventListener("change",e=>{setControl(key,e.target.value);scheduleSimulation()});
    });
    document.querySelectorAll(".preset").forEach(btn=>btn.addEventListener("click",()=>{
      const vals={down:[-5,-15,10,5,0,0],base:[0,0,0,0,0,0],up:[5,15,-3,0,0,0]}[btn.dataset.preset];
      controls.forEach(([k],i)=>setControl(k,vals[i]));scheduleSimulation();
    }));
    el("sim-reset").addEventListener("click",()=>{controls.forEach(([k])=>setControl(k,0));el("sim-code").value="";scheduleSimulation()});
    simCode.addEventListener("change",scheduleSimulation);
    scope.addEventListener("change",()=>{
      if(scope.value==="year"){
        if(!year.value)year.value=month.value.slice(0,4);
        setSimulationProducts([]);
      }else setSimulationProducts(current?.rows??[]);
      scenario=null;
      syncPeriodControls();
      renderScenario(null);
      scheduleSimulation();
    });
    function selectYear(){
      setSimulationProducts([]);
      scenario=null;
      renderScenario(null);
      scheduleSimulation();
    }
    year.addEventListener("change",selectYear);
    for(const [id,offset] of [["previous-year",-1],["next-year",1]]){
      el(id).onclick=()=>{
        const next=year.valueAsNumber+offset;
        if(next>=1000&&next<=2999){
          year.value=next;
          selectYear();
        }
      };
    }
    document.querySelectorAll(".jump").forEach(b=>b.addEventListener("click",()=>{location.hash="view="+b.dataset.target;window.scrollTo(0,0)}));
    document.querySelectorAll(".print-action").forEach(b=>b.addEventListener("click",()=>window.print()));
  }
  function drawActive(){
    if(active==="dashboard")drawDashboard();
    if(active==="reports")renderReport();
    if(active==="simulation")renderScenario(scenario);
  }
  window.GenkaAnalytics={
    show(v){active=v;syncPeriodControls();drawActive();if(v==="simulation")scheduleSimulation()},
    update(r,history){
      const changed=current?.period!==r.period;current=r;hist=history;
      if(scope.value==="month"){
        setSimulationProducts(r.rows,changed?"":simCode.value);
        if(changed){controls.forEach(([k])=>setControl(k,0));scenario=null;++requestCounter}
      }
      drawActive();if(active==="simulation")scheduleSimulation();
    }
  };
  setup();
  let resizeTimer;
  window.addEventListener("resize",()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(drawActive,100)});
  window.addEventListener("beforeprint",drawActive);
  refresh();
})();
