"""Render the same rows into four formats without external services."""
from pathlib import Path
from html import escape
import json,re,base64
from decimal import Decimal
from score import CRITERIA,WEIGHTS

def show(x):
    if isinstance(x,list): return " · ".join(show(v) for v in x) or "None recorded"
    if isinstance(x,dict): return " · ".join(str(k)+": "+show(v) for k,v in x.items()) or "None recorded"
    if isinstance(x,Decimal): return format(round(x,2),"f")
    return "Unknown" if x is None else str(x)

def sections(pairs,single=False):
    selected=[(p,r) for p,r in pairs if r["verdict"]!="Reject"][:5] if not single else pairs
    summary,market=[],[]
    for p,r in selected:
        route=next(iter(r["profitable"]),None) or next((k for k in r["models"] if r["channel_issues"][k] in ([],["Monthly sales unverified"],["No operating profit at expected sales"])),None)
        c=r["models"][route]["central"] if route else {}
        summary.append([r["name"],route,c.get("capital"),c.get("volume"),c.get("forecast"),r["score"],r["confidence"],r["verdict"]])
        market.append([r["name"],p.get("retail"),p.get("moq"),p.get("supplier_summary",p.get("suppliers")),p.get("competition"),p.get("demand")])
    yield "Commercial outlook · AED",["Product","Channel","Capital","Units / mo","Profit / mo","Score","Grade","Decision"],summary or [["No qualifying opportunities"]]
    if market:
        yield "Buying and selling in the UAE",["Product","Retail","MOQ","Supplier","Competition","Demand"],market
    for p,r in selected:
        name=p["name"]
        rows=[[k,show(p.get(k))] for k in ("retail","moq","suppliers","competition","demand","unknowns")]
        rows.extend([["Defensibility",r["defence"]],["Evidence gaps",r["evidence_gaps"]],
                     ["Decision reasons",r["reasons"]],["Channel constraints",r["channel_issues"]],
                     ["Independent challenge",p.get("critique")],["Basis for costs",p.get("cost_basis")],
                     ["Evidence grades",r["grades"]]])
        rows.extend(p.get("profile",{}).items())
        if p.get("image"):
            asset=p["image"]
            rows.append(["AI-generated concept" if asset.get("generated") else "Product photograph",asset.get("credit","Credit missing")])
        if r["models"]:
            rows.append(["Forecast by route", " | ".join(
                f"{channel} at {show(data['central']['volume'])} units per month, AED {show(data['central']['forecast'])}"
                for channel,data in r["models"].items())])
        yield name,["Assessment","Findings"],rows
        for channel,model in r["models"].items():
            yield name+" / "+channel+" · AED",["Scenario","Landed","Gross %","Contribution","Break-even","Target units","Capital"],[
                [k,c["landed"],c["gross_pct"],c["contribution"],c["break_even"],c["target_units"],c["capital"]] for k,c in model.items()]
            yield "Monthly operating profit · "+name+" / "+channel,["Units","Low","Central","High","Central payback (months)"],[
                [row["units"],model["low"]["rows"][i]["profit"],row["profit"],model["high"]["rows"][i]["profit"],row["payback_months"]] for i,row in enumerate(model["central"]["rows"])]
        yield "Opportunity score / "+name,["Criterion","Rating / 10","Weight %","Points"],[
            [label,value,w,round(w*value/10,2)] for label,value,w in zip(CRITERIA,p["ratings"],WEIGHTS)]
        if p.get("competitors"):
            yield "Alternatives / "+name,["Product","Comparison"],[[x.get("name"),x] for x in p["competitors"]]
        yield "Evidence / "+name,["Claim","Accessed","URL"],[[s.get("claim"),s.get("date"),s.get("url")] for s in p.get("sources",[]) if isinstance(s,dict)] or [["No documented sources"]]
    if not single:
        rejected=[[r["name"],r["reasons"] or "Below threshold"] for p,r in pairs if r["verdict"]=="Reject"]
        if rejected: yield "Rejected",["Product","Reason"],rejected

def html(blocks,images=None,print_mode=False):
    def row(vals,tag):
        return "<tr>"+"".join("<"+tag+">"+escape(show(v))+"</"+tag+">" for v in vals)+"</tr>"
    parts=[]
    for title,heads,rows in blocks:
        parts.append("<section><h2>"+escape(title)+"</h2><table>"+row(heads,"th")+"".join(row(r,"td") for r in rows)+"</table>")
        if heads[0]=="Assessment" and images and title in images:
            src,caption=images[title]
            parts.insert(len(parts)-1,'<figure><img style="max-height:170px" src="'+src+'"><figcaption>'+escape(caption)+'</figcaption></figure>')
        if heads[0]=="Units" and not print_mode:
            peak=max([1]+[abs(float(r[2])) for r in rows])
            for r in rows:
                colour="#0A4B5E" if float(r[2])>=0 else "#993D32"
                parts.append(f'<div>{r[0]} units · AED {r[2]}<div style="background:{colour};height:7px;width:{abs(float(r[2]))*95/peak:.2f}%"></div></div>')
        parts.append("</section>")
    template=Path(__file__).with_name("report.html").read_text(encoding="utf8")
    logo=Path.home()/"Desktop/NaturalHome/Branding/JPEG/Logo Blue.jpg"
    if logo.is_file():
        encoded=base64.b64encode(logo.read_bytes()).decode("ascii")
        template=template.replace("<header>",'<header><img width="60" src="data:image/jpeg;base64,'+encoded+'"> &nbsp; ')
    return template.replace("{{content}}","".join(parts))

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
                if isinstance(v,(float,int,Decimal)): c.value=float(v)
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
    images={}
    for p,r in pairs:
        asset=p.get("image") or {}
        filename=asset.get("file","")
        if not filename or not asset.get("credit"): continue
        image=(folder/filename).resolve()
        if not image.is_relative_to(folder.resolve()) or not image.is_file(): continue
        if image.suffix.lower() not in (".png",".jpg",".jpeg") or image.stat().st_size>4000000: continue
        mime="png" if image.suffix.lower()==".png" else "jpeg"
        label="AI-generated concept" if asset.get("generated") else "Product photograph"
        images[p["name"]]=("data:image/"+mime+";base64,"+base64.b64encode(image.read_bytes()).decode("ascii"),label+" · "+asset["credit"])
    files=[]
    for fmt in formats.split(","):
        if fmt not in ("html","md","pdf","xlsx"): raise ValueError(fmt)
        path=folder/(("dossier" if single else "report")+"."+fmt)
        tmp=path.with_name("new-"+path.name)
        if fmt=="xlsx": workbook(tmp,blocks)
        elif fmt=="html": tmp.write_text(html(blocks,images),encoding="utf8")
        elif fmt=="pdf":
            import pymupdf as pdf
            doc=html(blocks,images,True)
            css="body{font-size:10pt;background:white}main{padding:0}header{padding:10pt 12pt 13pt}h2{font-size:13pt;margin:11pt 0 6pt;page-break-after:avoid}td,th{overflow-wrap:anywhere;font-size:9pt;padding:3pt}tr{page-break-inside:avoid}table{table-layout:fixed}"
            story=pdf.Story(html=doc,user_css=css)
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
            with pdf.open(stream=buf.getvalue(),filetype="pdf") as finished:
                for index,page in enumerate(finished):
                    page.insert_text((32,824),f"Natural Home Intelligence    /    {index+1} of {len(finished)}",fontsize=8,color=(0.04,0.29,0.37))
                tmp.write_bytes(finished.tobytes(garbage=3,deflate=True))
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
