"use strict";
const selectedCompany=new URLSearchParams(location.search).get("company");
function scoped(path){return selectedCompany?path+(path.includes("?")?"&":"?")+"company="+encodeURIComponent(selectedCompany):path}
const $=id=>document.getElementById(id);
const month=$("period");
const local=new Date();
const currentMonth=local.getFullYear()+"-"+String(local.getMonth()+1).padStart(2,"0");
month.value=currentMonth;

function selectMonth(value){
  if(value===month.value)return;
  month.value=value;
  month.dispatchEvent(new Event("change", {bubbles:true}));
}

function moveMonth(offset){
  if(!/^[12]\d{3}-(0[1-9]|1[0-2])$/.test(month.value)||!month.validity.valid){selectMonth(currentMonth);return;}
  const [year,number]=month.value.split("-").map(Number);
  const index=year*12+number-1+offset;
  const next=Math.floor(index/12)+"-"+String(index%12+1).padStart(2,"0");
  if(next>=month.min&&next<=month.max)selectMonth(next);
}

const previousMonth=$("period-prev"), nextMonth=$("period-next");
previousMonth.onclick=()=>moveMonth(-1);
nextMonth.onclick=()=>moveMonth(1);
$("period-today").onclick=()=>selectMonth(currentMonth);
function updateMonthButtons(){
  previousMonth.disabled=month.value===month.min;
  nextMonth.disabled=month.value===month.max;
}
month.addEventListener("change",updateMonthButtons);
updateMonthButtons();
month.addEventListener("genka:move-month",event=>moveMonth(event.detail));

const periodControls=month.closest(".period-control");
let touchStart=null;
periodControls.addEventListener("touchstart",event=>{
  touchStart=event.touches.length===1?event.touches[0]:null;
},{passive:true});
periodControls.addEventListener("touchcancel",()=>{touchStart=null;});
periodControls.addEventListener("touchend",event=>{
  const start=touchStart;
  touchStart=null;
  if(!start||event.touches.length)return;
  const end=[...event.changedTouches].find(touch=>touch.identifier===start.identifier);
  if(!end)return;
  const dx=end.clientX-start.clientX, dy=end.clientY-start.clientY;
  if(Math.abs(dx)>=42&&Math.abs(dx)>Math.abs(dy)*1.5){
    event.preventDefault();
    moveMonth(dx<0?1:-1);
  }
},{passive:false});
const fmt=n=>n===null||n===undefined?"—":new Intl.NumberFormat(GenkaLanguage.current).format(n);
const yen=n=>n===null||n===undefined?"—":fmt(n)+" 円";
const pct=n=>n===null||n===undefined?"—":fmt(n)+"%";
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const sign=n=>n===null||n===undefined?"":n<0?"negative":"positive";
let products=[], report=null, view="dashboard", generation=0;
function notice(s,error=false){const x=$("notice");x.textContent=s;x.className=error?"error":"";x.hidden=false;}
async function api(path,method="GET",body){
  const options={method,headers:{"X-Genka-Request":"1"}};
  if(body!==undefined){options.headers["Content-Type"]="application/json";options.body=JSON.stringify(body)}
  const res=await fetch(scoped("/api/"+path),options);
  if(!res.ok){let detail;try{detail=(await res.json()).detail}catch{}throw Error(typeof detail==="string"?detail:detail?JSON.stringify(detail):"通信エラー "+res.status)}
  return res.json();
}
function rowEmpty(n,s){return '<tr><td colspan="'+n+'" class="data-empty">'+esc(s)+'</td></tr>'}
function display(viewName){
  view=viewName;
  document.querySelectorAll(".view").forEach(e=>e.hidden=e.id!==view);
  if(window.GenkaAnalytics)window.GenkaAnalytics.show(view);
  if(report)window.GenkaRecords?.update(view, products, report);
}
function metric(label,value,sub,cls=""){return '<div class="metric"><small>'+esc(label)+'</small><strong class="'+cls+'">'+esc(value)+'</strong><p>'+esc(sub)+'</p></div>'}
function line(label,value,cls=""){return '<div class="summary-line '+cls+'"><span>'+esc(label)+'</span><strong>'+esc(value)+'</strong></div>'}
function renderReport(){
  const t=report.totals, ready=report.rows.length>0;
  $("empty").hidden=products.length!==0;
  $("metrics").innerHTML=[
    metric("売上高",ready?yen(t.sales):"—",fmt(t.sold)+" 個販売"),
    metric("貢献利益",ready?yen(t.contribution):"—","貢献利益率 "+pct(t.contribution_rate),sign(t.contribution)),
    metric("営業利益（試算）",ready&&report.expense_entered?yen(t.operating_profit):"—",report.expense_entered?"固定費控除後":"月次経費未入力",sign(t.operating_profit)),
    metric("税引前利益（試算）",ready&&report.expense_entered?yen(t.pretax_estimate):"—",report.expense_entered?"利益率 "+pct(t.profit_rate):"月次経費未入力",sign(t.pretax_estimate))
  ].join("");
  $("structure").innerHTML=line("売上高",ready?yen(t.sales):"—")+line("販売分 製造原価",ready?yen(t.cost):"—")+line("変動販売費",ready?yen(t.variable_sales_total):"—")+line("貢献利益",ready?yen(t.contribution):"—","bold")+line("固定販売管理費",report.expense_entered?yen(t.fixed_sga):"未入力")+line("支払金利",report.expense_entered?yen(t.interest):"未入力");
  const be=report.expense_entered?t.break_even:null;
  const diff=be===null?null:t.sales-be;
  $("breakeven").innerHTML='<p class="big">'+esc(yen(be))+'</p>'+line("実績売上",ready?yen(t.sales):"—")+line("分岐点との差額",yen(diff),sign(diff))+'<p class="status-text '+sign(diff)+'">'+esc(be===null?"計算には正の貢献利益と月次経費が必要です。":diff>=0?"損益分岐点を上回っています。":"損益分岐点を下回っています。")+'</p><p class="note">営業損益ベース。金融費用を含みません。</p>';
  $("profit-rows").innerHTML=report.rows.length?report.rows.map(r=>'<tr><td translate="no"><strong>'+esc(r.name)+'</strong><span class="subtext">'+esc(r.code)+'</span></td><td class="num">'+fmt(r.sold)+'</td><td class="num">'+fmt(r.sales)+'</td><td class="num '+sign(r.contribution)+'">'+fmt(r.contribution)+'</td><td class="num">'+pct(r.contribution_rate)+'</td><td class="num '+sign(r.allocated_profit)+'">'+(report.expense_entered?fmt(r.allocated_profit):"—")+'</td><td class="num">'+fmt(r.closing_qty)+'</td></tr>').join(""):rowEmpty(7,"対象月の生産・販売実績がありません");
  $("export").href=scoped("/api/export?period="+encodeURIComponent(month.value));
}
function renderProducts(){
  $("product-rows").innerHTML=products.map((p,i)=>'<tr><td>'+esc(p.code)+'</td><td translate="no">'+esc(p.name)+'</td><td class="num">'+fmt(p.opening_qty)+'</td><td><button class="secondary edit-product" data-index="'+i+'">編集</button></td></tr>').join("")||rowEmpty(4,"商品がありません");
}
async function refresh(){
  const token=++generation, p=month.value;
  if(!p){notice("対象年月を選択してください",true);return}
  try{
    const range=$("trend-range")?.value;
    const historyMonths=range==="annual"?12+Number(p.slice(5)):range==="24"?24:12;
    const [ps,r,history]=await Promise.all([api("products"),api("report?period="+p),api("trend?period="+p+"&months="+historyMonths)]);
    if(token!==generation)return;
    products=ps;report=r;renderProducts();renderReport();
    window.GenkaRecords?.update(view, products, report);
    if(window.GenkaAnalytics)window.GenkaAnalytics.update(r,history);
  }catch(e){if(token===generation)notice(e.message,true)}
}
month.addEventListener("change",refresh);
$("trend-range").addEventListener("change",refresh);
$("product-rows").addEventListener("click",e=>{if(e.target.matches(".edit-product")){const p=products[Number(e.target.dataset.index)],f=$("product-form");for(const key of Object.keys(p))f.elements[key].value=p[key];f.scrollIntoView({behavior:"smooth"})}});
function formData(f){const data=Object.fromEntries(new FormData(f));for(const el of f.elements)if(el.type==="number")data[el.name]=Number(el.value);return data}
function submit(id,handler){
  $(id).addEventListener("submit",async e=>{e.preventDefault();const f=e.currentTarget,b=f.querySelector('button[type="submit"]');b.disabled=true;try{await handler(formData(f));notice("保存しました");await refresh()}catch(x){notice(x.message,true)}finally{b.disabled=false}})
}
submit("product-form",p=>api("products/"+encodeURIComponent(p.code),"PUT",p));
$("demo").addEventListener("click",async()=>{if(!confirm(GenkaLanguage.text("架空のサンプル商品・実績・費用を登録しますか？")))return;try{await api("demo?period="+month.value,"POST");notice("架空サンプルを登録しました");await refresh()}catch(e){notice(e.message,true)}});
