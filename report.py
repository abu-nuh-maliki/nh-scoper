"""Render the same rows into four formats without external services."""
from pathlib import Path
from html import escape
import json,re

def show(x):
    if isinstance(x,(dict,list)): return json.dumps(x,ensure_ascii=False)
    return "Unknown" if x is None else str(x)

def sections(pairs,single=False):
    selected=[(p,r) for p,r in pairs if r["verdict"]!="Reject"][:5] if not single else pairs
    summary=[]
    for p,r in selected:
        for channel,m in r["models"].items():
            c=m["central"]
            summary.append([r["name"],channel,c["capital"],c["rows"][2]["profit"],r["score"],r["confidence"],r["verdict"]])
        if not r["models"]:
            summary.append([r["name"],"Unknown",None,None,r["score"],r["confidence"],r["verdict"]])
    yield "Commercial outlook · AED",["Product","Channel","Capital","Profit at 250 units","Score","Grade","Decision"],summary or [["No qualifying opportunities"]]
    for p,r in selected:
        name=p["name"]
        rows=[[k,show(p.get(k))] for k in ("retail","moq","suppliers","competition","demand","unknowns")]
        rows.extend([["Defensibility",r["defence"]],["Decision reasons",r["reasons"]]])
        rows.extend(p.get("profile",{}).items())
        yield name,["Assessment","Findings"],rows
        for channel,model in r["models"].items():
            yield name+" / "+channel,["Scenario","Landed","Gross %","Contribution","Break-even","Target units","Capital"],[
                [k,c["landed"],c["gross_pct"],c["contribution"],c["break_even"],c["target_units"],c["capital"]] for k,c in model.items()]
            yield "Monthly operating profit · "+channel,["Units","Low","Central","High","Central payback (months)"],[
                [row["units"],model["low"]["rows"][i]["profit"],row["profit"],model["high"]["rows"][i]["profit"],row["payback_months"]] for i,row in enumerate(model["central"]["rows"])]
        yield "Evidence / "+name,["Claim","Accessed","URL"],[[s.get("claim"),s.get("date"),s.get("url")] for s in p.get("sources",[]) if isinstance(s,dict)] or [["No documented sources"]]
    if not single:
        rejected=[[r["name"],r["reasons"] or "Below threshold"] for p,r in pairs if r["verdict"]=="Reject"]
        if rejected: yield "Rejected",["Product","Reason"],rejected

def html(blocks):
    def row(vals,tag):
        return "<tr>"+"".join("<"+tag+">"+escape(show(v))+"</"+tag+">" for v in vals)+"</tr>"
    parts=[]
    for title,heads,rows in blocks:
        parts.append("<section><h2>"+escape(title)+"</h2><table>"+row(heads,"th")+"".join(row(r,"td") for r in rows)+"</table>")
        if heads[0]=="Units":
            peak=max([1]+[abs(float(r[2])) for r in rows])
            for r in rows:
                colour="#0A4B5E" if float(r[2])>=0 else "#993D32"
                parts.append(f'<div>{r[0]} units · AED {r[2]}<div style="background:{colour};height:7px;width:{abs(float(r[2]))*95/peak:.2f}%"></div></div>')
        parts.append("</section>")
    return Path(__file__).with_name("report.html").read_text(encoding="utf8").replace("{{content}}","".join(parts))

def workbook(path,blocks):
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.utils import get_column_letter
    from openpyxl.chart import LineChart,Reference
    book=Workbook()
    book.remove(book.active)
    for i,(title,heads,rows) in enumerate(blocks,1):
        ws=book.create_sheet(str(i)+" "+re.sub(r"[^a-zA-Z0-9 ]","",title)[:24])
        ws.freeze_panes="A3"
        ws.merge_cells(start_row=1,start_column=1,end_row=1,end_column=len(heads))
        for j,values in enumerate([[title],heads,*rows],1):
            for k,v in enumerate(values,1):
                c=ws.cell(j,k)
                if isinstance(v,(float,int)): c.value=v
                else:
                    c.value=show(v)
                    c.data_type="s"
                c.font=Font(name="Calibri",bold=j<3,color="FFFFFF" if j<3 else "1B4A56")
                c.fill=PatternFill("solid",fgColor="0A4B5E" if j<3 else "F2EFEB")
                c.alignment=Alignment(wrap_text=True,vertical="center")
                ws.column_dimensions[get_column_letter(k)].width=65 if len(heads)<=3 and k>1 else 24
            ws.row_dimensions[j].height=36 if j<3 else min(400,30+15*max(len(show(v))//24 for v in values))
        if heads[0]=="Units":
            chart=LineChart()
            chart.title="Monthly profit (AED)"
            chart.add_data(Reference(ws,min_col=2,max_col=4,min_row=2,max_row=ws.max_row),titles_from_data=True)
            chart.set_categories(Reference(ws,min_col=1,min_row=3,max_row=ws.max_row))
            ws.add_chart(chart,"A11")
    book.save(path)

def render(folder,pairs,formats,single=False):
    blocks=list(sections(pairs,single))
    files=[]
    for fmt in formats.split(","):
        if fmt not in ("html","md","pdf","xlsx"): raise ValueError(fmt)
        path=folder/(("dossier" if single else "report")+"."+fmt)
        tmp=path.with_name("new-"+path.name)
        if fmt=="xlsx": workbook(tmp,blocks)
        elif fmt=="html": tmp.write_text(html(blocks),encoding="utf8")
        elif fmt=="pdf":
            import pymupdf as pdf
            story=pdf.Story(html=html(blocks),user_css="body{font-size:9pt;background:white}h2{font-size:14pt}td,th{overflow-wrap:anywhere;font-size:8pt}table{table-layout:fixed}")
            import io
            buf=io.BytesIO()
            writer=pdf.DocumentWriter(buf)
            paper=pdf.paper_rect("a4")
            for _ in range(500):
                dev=writer.begin_page(paper)
                more,_=story.place(paper+(32,32,-32,-32))
                story.draw(dev)
                writer.end_page()
                if not more: break
            else: raise ValueError("PDF overflow")
            writer.close()
            tmp.write_bytes(buf.getvalue())
        else:
            lines=["# Natural Home Intelligence"]
            for title,heads,rows in blocks:
                lines.extend(["","## "+escape(title),""])
                for vals in [heads,["---"]*len(heads),*rows]:
                    lines.append("| "+" | ".join(escape(show(v)).replace("|","&#124;").replace("\n"," ") for v in vals)+" |")
            tmp.write_text("\n".join(lines),encoding="utf8")
        tmp.replace(path)
        files.append(str(path))
    return files
