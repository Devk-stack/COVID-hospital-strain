"""Self-contained interactive HTML executive dashboard (Plotly), consulting look."""
import plotly.graph_objects as go, plotly.io as pio
from plotly.subplots import make_subplots
NAVY="#051C2C"; BLUE="#1F40E6"; SKY="#00A9F4"; TEAL="#12A5A0"; GREY="#8C96A3"; RED="#D1342F"; AMBER="#F2A900"; GREEN="#2E9E5B"
SEQ=[BLUE,SKY,NAVY,TEAL,GREY,AMBER]
pio.templates["consult"]=go.layout.Template(layout=dict(font=dict(family="Helvetica, Arial, sans-serif",size=12,color="#26323F"),
    colorway=SEQ,paper_bgcolor="white",plot_bgcolor="white",margin=dict(l=50,r=20,t=50,b=40),
    xaxis=dict(showgrid=False,linecolor="#D9DEE5",zeroline=False),yaxis=dict(gridcolor="#E8ECF1",zeroline=False,linecolor="#D9DEE5"),
    legend=dict(orientation="h",y=-0.18),title=dict(x=0.0,font=dict(size=14,color=NAVY))))
pio.templates.default="consult"
def page(path,title,headline,kpis,figs,notes=None,source=None):
    """kpis: [(label,value,sub)]; figs: [(action_title,fig,width_cols)] """
    tiles="".join(f'<div class="k"><div class="kv">{v}</div><div class="kl">{l}</div><div class="ks">{s}</div></div>' for l,v,s in kpis)
    blocks=[]; first=True
    for t,fig,w in figs:
        fig.update_layout(title=None,height=380,margin=dict(l=50,r=30,t=10,b=40)); fig.update_xaxes(automargin=True); fig.update_yaxes(automargin=True)
        html=fig.to_html(full_html=False,include_plotlyjs=True if first else False,config={"displayModeBar":False}); first=False
        blocks.append(f'<section class="c w{w}"><h3>{t}</h3>{html}</section>')
    note="".join(f"<li>{n}</li>" for n in (notes or []))
    src=f'<p class="src">Source: {source}</p>' if source else ""
    open(path,"w").write(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
body{{margin:0;font-family:Helvetica,Arial,sans-serif;background:#F4F6F9;color:#26323F}}
header{{background:{NAVY};color:#fff;padding:28px 40px}} header h1{{margin:0 0 6px;font-size:24px}} header p{{margin:0;color:#B8C4D2;font-size:15px;max-width:900px}}
main{{padding:24px 40px;max-width:1280px;margin:auto}} .kp{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin-bottom:20px}}
.k{{background:#fff;border-left:4px solid {BLUE};padding:14px 16px;border-radius:4px}} .kv{{font-size:28px;font-weight:700;color:{NAVY}}} .kl{{font-size:13px;color:#3A4654}} .ks{{font-size:12px;color:{GREY}}}
.g{{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}} .c{{background:#fff;padding:16px;border-radius:4px}} .c h3{{margin:0 0 4px;font-size:15px;color:{NAVY}}} .w2{{grid-column:span 2}}
.n{{background:#fff;padding:14px 20px;border-radius:4px;margin-top:16px}} .n h3{{margin:0;color:{NAVY}}} .src{{font-size:12px;color:{GREY}}}
@media(max-width:800px){{.g{{grid-template-columns:1fr}}.w2{{grid-column:auto}}main,header{{padding:16px}}}}
</style></head><body><header><h1>{title}</h1><p>{headline}</p></header><main><div class="kp">{tiles}</div>
<div class="g">{''.join(blocks)}</div><div class="n"><h3>Recommendations</h3><ul>{note}</ul></div>{src}</main></body></html>""")
