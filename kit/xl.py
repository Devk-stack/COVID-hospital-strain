"""Excel helpers: formula-driven executive workbook (xlsxwriter) + native-pivot workbook (LibreOffice)."""
import xlsxwriter, os, pandas as pd
from xlsxwriter.utility import xl_rowcol_to_cell, xl_col_to_name
NAVY="#051C2C"; BLUE="#1F40E6"; SKY="#00A9F4"; GREY="#8C96A3"; LIGHT="#E8ECF1"
def _col(df,c): return list(df.columns).index(c)
def build(path,title,subtitle,kpis,tables,charts,notes=None,source=None):
    """Two passes: write formulas, let LibreOffice calculate them, write again with the results cached so every viewer shows numbers (Excel recalculates anyway)."""
    _build(path,title,subtitle,kpis,tables,charts,notes,source)
    try:
        from . import pivot
        pos=[((3 if i<6 else 6),(1+(i%6)*2 if len(kpis)>6 else 1+i*2)) for i in range(len(kpis))]
        vals=pivot.read_values(path,"Executive Summary",pos)
        _build(path,title,subtitle,kpis,tables,charts,notes,source,cache=vals)
    except Exception as e: print('cache pass skipped:',e)
def _build(path,title,subtitle,kpis,tables,charts,notes=None,source=None,cache=None):
    wb=xlsxwriter.Workbook(path,{"nan_inf_to_errors":True})
    h1=wb.add_format({"bold":True,"font_size":18,"font_color":NAVY}); sub=wb.add_format({"font_color":GREY,"font_size":10})
    kv=wb.add_format({"bold":True,"font_size":20,"font_color":NAVY,"align":"left","valign":"vcenter","left":5,"left_color":BLUE,"bg_color":"#F4F6F9"})
    kl=wb.add_format({"font_size":9,"font_color":"#3A4654","left":5,"left_color":BLUE,"bg_color":"#F4F6F9","text_wrap":True,"valign":"top"})
    nf=wb.add_format({"font_size":10,"text_wrap":True,"valign":"top"}); hh=wb.add_format({"bold":True,"font_color":NAVY,"font_size":12})
    ws=wb.add_worksheet("Executive Summary"); ws.hide_gridlines(2); ws.set_column("A:A",2); ws.set_column("B:M",14)
    ws.write("B1",title,h1); ws.write("B2",subtitle,sub)
    sheets={}
    for name,df in tables.items():
        s=wb.add_worksheet(name[:31]); sheets[name]=s
        cols=[{"header":str(c)} for c in df.columns]
        s.add_table(0,0,len(df),len(df.columns)-1,{"data":df.values.tolist(),"columns":cols,"style":"Table Style Light 9","name":"t_"+"".join(ch for ch in name if ch.isalnum())})
        for i,c in enumerate(df.columns): s.set_column(i,i,max(12,min(32,len(str(c))+4)))
        s.freeze_panes(1,0)
    # KPI tiles (formulas so the numbers are live)
    for i,(label,formula,fmt) in enumerate(kpis):
        c=1+(i%6)*2 if len(kpis)>6 else 1+i*2
        r=3 if i<6 else 6
        f=wb.add_format({"bold":True,"font_size":20,"font_color":NAVY,"align":"left","valign":"vcenter","left":5,"left_color":BLUE,"bg_color":"#F4F6F9","num_format":fmt})
        ws.merge_range(r,c,r,c+1,"",f); ws.write_formula(r,c,formula,f,(cache[i] if cache else 0))
        ws.merge_range(r+1,c,r+1,c+1,label,kl)
    ws.set_row(3,34); ws.set_row(6,34); ws.set_row(4,28); ws.set_row(7,28)
    for ch in charts:
        df=tables[ch["table"]]; sn=ch["table"][:31]; n=len(df) if "top" not in ch else min(ch["top"],len(df))
        c=wb.add_chart({"type":ch.get("type","column")})
        for j,v in enumerate(ch["vals"]):
            ser={"name":v,"categories":[sn,1,_col(df,ch["cat"]),n,_col(df,ch["cat"])],"values":[sn,1,_col(df,v),n,_col(df,v)],
                 "fill":{"color":[BLUE,SKY,NAVY,GREY][j%4]},"line":{"color":[BLUE,SKY,NAVY,GREY][j%4]}}
            if ch.get("type")=="line": ser.pop("fill"); ser["line"]={"color":[BLUE,SKY,NAVY,GREY][j%4],"width":2.25}
            c.add_series(ser)
        c.set_title({"name":ch["title"],"name_font":{"size":11,"bold":True,"color":NAVY}})
        c.set_legend({"position":"bottom"} if len(ch["vals"])>1 else {"none":True}); c.set_size({"width":ch.get("w",620),"height":ch.get("h",300)})
        c.set_y_axis({"major_gridlines":{"visible":True,"line":{"color":LIGHT}},"line":{"none":True}})
        c.set_chartarea({"border":{"none":True}}); ws.insert_chart(ch["anchor"],c)
    r0=ch_row=int(max([int("".join(x for x in ch["anchor"] if x.isdigit())) for ch in charts]+[10]))+17
    ws.write(r0,1,"Recommendations",hh)
    for i,n in enumerate(notes or []): ws.merge_range(r0+1+i,1,r0+1+i,10,f"{i+1}. {n}",nf); ws.set_row(r0+1+i,30)
    if source: ws.write(r0+len(notes or [])+2,1,"Source: "+source,sub)
    wb.close()
def pivot_workbook(path,df,pivots,data_sheet="Data"):
    from . import pivot
    tmp=path+".tmp.xlsx"; df.to_excel(tmp,index=False,sheet_name=data_sheet)
    pivot.add_pivots(tmp,path,data_sheet,pivots); os.remove(tmp)
