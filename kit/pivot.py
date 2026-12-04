"""Create NATIVE Excel PivotTables by driving headless LibreOffice (UNO), then saving as .xlsx."""
import subprocess, time, os, uno
from com.sun.star.beans import PropertyValue
from com.sun.star.table import CellRangeAddress, CellAddress
from com.sun.star.sheet.DataPilotFieldOrientation import ROW, COLUMN, DATA, PAGE
from com.sun.star.sheet.GeneralFunction import SUM as F_SUM, AVERAGE as F_AVG, COUNT as F_COUNT, MAX as F_MAX, MIN as F_MIN
FUNCS={"sum":F_SUM,"avg":F_AVG,"count":F_COUNT,"max":F_MAX,"min":F_MIN}
def _pv(n,v):
    p=PropertyValue(); p.Name=n; p.Value=v; return p
def _connect(port=2002):
    local=uno.getComponentContext()
    res=local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver",local)
    for _ in range(40):
        try: return res.resolve(f"uno:socket,host=localhost,port={port};urp;StarOffice.ComponentContext")
        except Exception: time.sleep(1)
    raise RuntimeError("LibreOffice not reachable")
def start_office(port=2002):
    subprocess.Popen(["soffice","--headless","--invisible","--norestore",f"--accept=socket,host=localhost,port={port};urp;"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    time.sleep(6)
def add_pivots(src_xlsx, out_xlsx, data_sheet, pivots, sheet_name="Pivots"):
    """pivots: list of dict(name, rows=[...], cols=[...], data=[(field,'sum'|'avg'|'count')], pages=[...], row=int start row, col=int start col)"""
    ctx=_connect(); desktop=ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop",ctx)
    doc=desktop.loadComponentFromURL("file://"+os.path.abspath(src_xlsx),"_blank",0,(_pv("Hidden",True),))
    sheets=doc.Sheets; data=sheets.getByName(data_sheet)
    cur=data.createCursor(); cur.gotoEndOfUsedArea(False)
    last_row=cur.RangeAddress.EndRow; last_col=cur.RangeAddress.EndColumn
    headers=[data.getCellByPosition(c,0).String for c in range(last_col+1)]
    idx=sheets.ElementNames.index(data_sheet)
    sheets.insertNewByName(sheet_name,idx+1); tgt=sheets.getByName(sheet_name)
    dps=tgt.getDataPilotTables()
    for p in pivots:
        desc=dps.createDataPilotDescriptor()
        desc.setSourceRange(CellRangeAddress(idx,0,0,last_col,last_row))
        fields=desc.getDataPilotFields()
        def f(n): return fields.getByIndex(headers.index(n))
        for n in p.get("rows",[]): f(n).Orientation=ROW
        for n in p.get("cols",[]): f(n).Orientation=COLUMN
        for n in p.get("pages",[]): f(n).Orientation=PAGE
        for n,fn in p["data"]:
            d=f(n); d.Orientation=DATA; d.Function=FUNCS[fn]
        dps.insertNewByName(p["name"],CellAddress(idx+1,p.get("col",0),p.get("row",0)),desc)
    # readable number format on the pivot output (Excel keeps it on refresh)
    from com.sun.star.lang import Locale
    nfm=doc.NumberFormats; key=nfm.queryKey("0.00",Locale(),False)
    if key==-1: key=nfm.addNew("0.00",Locale())
    tgt.getCellRangeByName("B1:Z120").NumberFormat=key
    doc.storeToURL("file://"+os.path.abspath(out_xlsx),(_pv("FilterName","Calc MS Excel 2007 XML"),))
    doc.close(True)

def read_values(xlsx, sheet, positions):
    """Open the workbook in LibreOffice, recalculate, and return the numeric value at each (row, col)."""
    ctx=_connect(); desktop=ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop",ctx)
    doc=desktop.loadComponentFromURL("file://"+os.path.abspath(xlsx),"_blank",0,(_pv("Hidden",True),))
    try:
        doc.calculateAll(); sh=doc.Sheets.getByName(sheet)
        return [sh.getCellByPosition(c,r).Value for r,c in positions]
    finally: doc.close(True)
