"""One-page A4 Japanese executive management report, generated from the database snapshot."""
from io import BytesIO
from decimal import Decimal
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

FONT = "HeiseiKakuGo-W5"
pdfmetrics.registerFont(UnicodeCIDFont(FONT))
NAVY=colors.HexColor("#17385D")
BLUE=colors.HexColor("#1D5CB1")
TEAL=colors.HexColor("#087568")
RED=colors.HexColor("#B42318")
INK=colors.HexColor("#1D2B3B")
MUTED=colors.HexColor("#4F647B")
LINE=colors.HexColor("#D8E2EE")
PALE=colors.HexColor("#EFF5FC")

def number(x):
    return "未算定" if x is None else f"{x:,}"

def delta(a,b):
    return None if a is None or b is None else a-b

def signed(x):
    return "未算定" if x is None else f"{x:+,}"

def pct(x):
    return "未算定" if x is None else f"{x:.1f}%"

def trim(s,width,size):
    s=str(s).replace("\n"," ").replace("\r"," ").replace("\t"," ")
    if pdfmetrics.stringWidth(s,FONT,size)<=width:return s
    while s and pdfmetrics.stringWidth(s+"…",FONT,size)>width:s=s[:-1]
    return s+"…"

def generate_pdf(report, trend):
    out=BytesIO();c=canvas.Canvas(out,pagesize=A4,pageCompression=1)
    W,H=A4; m=33; rw=W-2*m
    c.setTitle(f"GenkaFlow Monthly Report {report['period']}")
    c.setAuthor("GenkaFlow")
    def text(x,y,s,size=10,color=INK,align="left",max_width=None):
        s=str(s)
        if max_width:
            while size>7 and pdfmetrics.stringWidth(s,FONT,size)>max_width:size-=.5
            s=trim(s,max_width,size)
        c.setFont(FONT,size);c.setFillColor(color)
        draw={"left":c.drawString,"right":c.drawRightString,"center":c.drawCentredString}[align]
        draw(x,H-y,s)
    def rect(x,y,w,h,fill,stroke=None):
        c.setFillColor(fill);c.setStrokeColor(stroke or fill);c.rect(x,H-y-h,w,h,fill=1,stroke=bool(stroke))
    def line(x1,y1,x2,y2,color=LINE):
        c.setStrokeColor(color);c.setLineWidth(.6);c.line(x1,H-y1,x2,H-y2)
    def section(y,title,sub=""):
        rect(m,y-9,3,13,BLUE);text(m+9,y+1,title,11,NAVY)
        if sub:text(W-m,y+1,sub,8,MUTED,"right")
    now=trend[-1];prev=trend[-2] if len(trend)>1 else {}
    rows=report["rows"];t=report["totals"];complete=bool(rows) and report["expense_entered"]
    be=now["break_even"]
    safety=(float(Decimal(now["sales"]-be)/Decimal(now["sales"])*100)
            if be is not None and now["sales"] and now["sales"]>0 else None)
    # Header and summary metrics.
    rect(0,0,W,59,NAVY)
    text(m,22,"GenkaFlow  /  MANAGEMENT REPORT",10,colors.white)
    text(m,45,"月次経営レポート",20,colors.white)
    text(W-m,43,report["period"].replace("-","年 ")+"月",15,colors.white,"right")
    status="登録済み実績に基づく管理会計試算" if complete else "注意：生産・販売実績または月次経費が未入力です。未算定項目は「未算定」と表示。"
    text(m,77,status,9,MUTED,max_width=rw)
    gap=7;cw=(rw-3*gap)/4
    def kpi(i,label,value,sub,negative=False):
        x=m+i*(cw+gap);rect(x,87,cw,59,PALE,LINE)
        text(x+8,101,label,9,MUTED,max_width=cw-16)
        text(x+8,120,value,14,RED if negative else NAVY,max_width=cw-16)
        text(x+8,135,sub,8,MUTED,max_width=cw-16)
    def prior(k):
        d=delta(now.get(k),prev.get(k))
        return "前月差 "+signed(d)+"円" if d is not None else "前月比較不可"
    kpi(0,"売上高",number(now["sales"])+"円" if now["sales"] is not None else "未算定",prior("sales"))
    kpi(1,"税引前利益（試算）",number(now["pretax_estimate"])+"円" if now["pretax_estimate"] is not None else "未算定",prior("pretax_estimate"),(now["pretax_estimate"] or 0)<0)
    kpi(2,"貢献利益率",pct(now["contribution_rate"]),"変動費控除後")
    kpi(3,"損益分岐点余裕率",pct(safety),"営業損益ベース",safety is not None and safety<0)
    # Six-month revenue & contribution chart (bar pairs) and compact cost / BE summary.
    section(165,"売上・収益の推移と損益分岐点","金額：円 ／ グラフ：万円")
    chart_w=rw*.57; chart_x=m; right_x=chart_x+chart_w+13; right_w=rw-chart_w-13
    six=trend[-6:]
    values=[v/10000 for r in six for v in (r["sales"],r["contribution"]) if v is not None]
    text(chart_x,183,"直近6か月",9,MUTED)
    rect(chart_x+78,176,7,7,BLUE);text(chart_x+88,183,"売上高",8,MUTED)
    rect(chart_x+140,176,7,7,TEAL);text(chart_x+150,183,"貢献利益",8,MUTED)
    top=193;bottom=284;left=chart_x+38;right=chart_x+chart_w-4
    if values:
        lo=min(0,*values);hi=max(0,*values)
        if lo==hi:hi=1
        scale=hi-lo
        pos=lambda v: top+(hi-v)/scale*(bottom-top)
        for v in (lo,(lo+hi)/2,hi):
            y=pos(v);line(left,y,right,y);text(left-4,y+3,f"{v:,.1f}",7,MUTED,"right",33)
        zero=pos(0);line(left,zero,right,zero)
        group=(right-left)/len(six);bw=min(13,group*.26)
        for i,r in enumerate(six):
            x=left+group*(i+.5)
            for j,(key,col) in enumerate((("sales",BLUE),("contribution",TEAL))):
                v=r[key]
                if v is None:continue
                y=pos(v/10000);rect(x+(j-1)*bw,min(y,zero),bw-1,max(.7,abs(zero-y)),RED if v<0 else col)
            text(x,bottom+12,r["period"][5:]+"月",8,MUTED,"center")
    else:text(chart_x+chart_w/2,243,"実績データなし",10,MUTED,"center")
    cost_values=[("販売分 製造原価",now["cost"]),("変動販売費",now["variable_sales_total"]),("貢献利益",now["contribution"]),("固定販売管理費",now["fixed_sga"]),("営業損益分岐点",be),("売上との差額",delta(now["sales"],be))]
    for i,(label,v) in enumerate(cost_values):
        y=188+i*18
        if i>=4:rect(right_x,y-11,right_w,17,PALE)
        text(right_x+3,y,label,9,MUTED,max_width=right_w*.54)
        text(right_x+right_w-3,y,number(v),10,RED if v is not None and v<0 else INK,"right",right_w*.55)
        line(right_x,y+5,right_x+right_w,y+5)
    # Tables have a fixed row budget. This guarantees one page for any data volume.
    section(318,"月次損益・前月比較","円・個")
    widths=[rw*.28,rw*.24,rw*.24,rw*.24]
    def table(y,headers,data,widths,red_cols=()):
        x=m;rh=17
        rect(x,y,sum(widths),rh,PALE)
        xx=x
        for i,(h,w) in enumerate(zip(headers,widths)):
            text(xx+5 if i==0 else xx+w-5,y+12,h,8.5,NAVY,"left" if i==0 else "right",w-10);xx+=w
        for j,row in enumerate(data):
            yy=y+rh*(j+1)
            if j%2==1:rect(x,yy,sum(widths),rh,colors.HexColor("#F8FAFC"))
            xx=x
            for i,(v,w) in enumerate(zip(row,widths)):
                display=v if isinstance(v,str) else number(v)
                color=RED if i in red_cols and isinstance(v,(int,float)) and v<0 else INK
                text(xx+5 if i==0 else xx+w-5,yy+12,display,9,color,"left" if i==0 else "right",w-10);xx+=w
            line(x,yy+rh,x+sum(widths),yy+rh)
    fields=[("売上高","sales"),("販売数量（個）","sold"),("貢献利益","contribution"),("固定販売管理費","fixed_sga"),
            ("営業利益（試算）","operating_profit"),("支払金利","interest"),("税引前利益（試算）","pretax_estimate")]
    table(328,["指標","前月","当月","増減"],[(label,prev.get(k),now.get(k),signed(delta(now.get(k),prev.get(k)))) for label,k in fields],widths,(2,))
    section(486,"注目商品：貢献利益 上位3・下位2","円・％")
    sorted_rows=sorted(rows,key=lambda r:(-r["contribution"],r["code"]))
    focus=sorted_rows if len(sorted_rows)<=5 else sorted_rows[:3]+sorted_rows[-2:]
    pdata=[(r["name"],r["sales"],r["contribution"],pct(r["contribution_rate"]),r["allocated_profit"] if report["expense_entered"] else None) for r in focus]
    if not pdata:pdata=[("商品実績なし",None,None,"未算定",None)]
    table(496,["商品","売上高","貢献利益","貢献率","配賦後利益"],pdata,[rw*.28,rw*.19,rw*.19,rw*.13,rw*.21],(2,4))
    # Decision prompts: short fixed-length strings, no speculative judgement.
    section(622,"経営判断のポイント")
    findings=[]
    if not complete:
        findings.append("実績・月次経費の登録を確認し、未入力を解消してから採算を判断する。")
    else:
        d=delta(now["sales"],prev.get("sales"))
        findings.append("前月実績がなく売上の比較はできない。次月以降に推移を確認する。" if d is None else
                        "売上が前月比減少。販売数量と価格の変化を確認する。" if d<0 else
                        "売上は前月と同額。原価率・固定費の変化を確認する。" if d==0 else
                        "売上が前月比増加。貢献利益と固定費の変化も確認する。")
        findings.append("損益分岐点は算定不能。貢献利益・売上を確認する。" if safety is None else
                        "営業損益分岐点を下回る。単価・原価・固定費の改善案を試算する。" if safety<0 else
                        "営業損益分岐点以上。需要減・原価上昇時の余裕を試算する。")
    if rows:
        negatives=sum(r["contribution"]<0 for r in rows)
        findings.append(f"貢献利益が赤字の商品は{negatives}件。価格・製造原価などを見直す。" if negatives else
                        "登録商品に貢献利益の赤字はない。配賦後利益と販売構成も確認する。")
    for i,s in enumerate(findings[:3]):
        y=641+i*21;rect(m,y-9,12,12,BLUE);text(m+6,y,str(i+1),8,colors.white,"center")
        text(m+19,y,s,10,INK,max_width=rw-19)
    # Definitions and source scope, intentionally not footnote-sized.
    line(m,713,W-m,713)
    text(m,729,"計算基準：標準単価による管理会計。営業損益分岐点に支払金利は含まない。",8,MUTED,max_width=rw)
    text(m,743,"配賦後利益は固定費・金利の販売数量配賦後。配賦後赤字のみで製造中止を判断しない。",8,MUTED,max_width=rw)
    text(m,757,"未算定：未入力または算定条件未成立。正式な決算書・在庫評価・資金繰り表ではない。明細は画面・CSVへ。",8,MUTED,max_width=rw)
    text(m,798,"GenkaFlow v0.2  |  経営者向け月次レポート（登録済み実績）",8,MUTED)
    text(W-m,798,"1 / 1",8,MUTED,"right")
    c.showPage();c.save()
    return out.getvalue()
