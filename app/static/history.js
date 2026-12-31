"use strict";
async function historyView(){
 const d=await companyInfo(), h=await call("history");
 find("policy").hidden=d.role!=="admin";
 find("policy").elements.solo.checked=h.policy.solo;
 find("policy").elements.warning.value=h.policy.warning;
 bind("actuals",a=>call("actuals","PUT",{...a,unit:+a.unit,months:+a.months}));
 bind("verify",a=>call("verify?"+new URLSearchParams(a),"POST"));
 bind("policy",a=>call("policy","PUT",{...a,solo:!!a.solo}));
 const form=find("allocate");
 for(const s of d.segments){const label=element(form,"label",s.name+" 固有費（固定費内数・円）");const field=element(label,"input","");field.type="number";field.min="0";field.name=s.code}
 form.onsubmit=async e=>{e.preventDefault();try{const {period,basis,...costs}=Object.fromEntries(new FormData(form));const direct=Object.fromEntries(Object.entries(costs).filter(([,v])=>+v));const rows=await call("allocation","POST",{period,basis,direct});const box=table(period+" 配賦試算・現行区分（円）",{segment:"事業",margin:"限界利益",before:"配賦前利益",common:"共通費",after:"配賦後利益"},rows);box.scrollIntoView()}catch(err){fail(err)}};
 const cols={period:"期間",sales:"売上",variable:"変動費",fixed:"固定費",contribution:"限界利益",contribution_rate:"率%",operating_profit:"営業利益",break_even:"分岐点売上",safety:"余裕%",sources:"出典"};
 const series=h.series.reverse().map(r=>({...r,period:r.year+(r.quarter?" Q"+r.quarter:"年")+" ("+r.coverage+"/"+r.expected+")"}));
 table("長期実績・直近順",{...cols},series.filter(r=>!r.quarter));
 table("四半期実績・直近順",cols,series.filter(r=>r.quarter));
 table("月次実績・直近順",{...cols,change:"前月比%",flag:"警告"},h.monthly.reverse().map(r=>({...r,flag:r.warning?"変動大":""})));
 table("変更履歴",{recorded:"日時",period:"期間",actor:"操作者",action:"操作",detail:"内容"},h.journal);
}
historyView().catch(fail);
