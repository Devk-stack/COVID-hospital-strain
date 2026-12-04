"""Consulting-style chart theme + helpers (shared by all projects)."""
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

NAVY="#051C2C"; BLUE="#1F40E6"; SKY="#00A9F4"; TEAL="#12A5A0"; GREY="#8C96A3"; LIGHT="#D9DEE5"; RED="#D1342F"; AMBER="#F2A900"; GREEN="#2E9E5B"
PALETTE=[BLUE,SKY,NAVY,TEAL,GREY,AMBER]

def apply():
    mpl.rcParams.update({
        "font.family":"DejaVu Sans","font.size":10,"axes.edgecolor":LIGHT,"axes.linewidth":0.8,
        "axes.spines.top":False,"axes.spines.right":False,"axes.grid":True,"axes.grid.axis":"y",
        "grid.color":LIGHT,"grid.linewidth":0.6,"axes.axisbelow":True,"xtick.color":"#3A4654","ytick.color":"#3A4654",
        "axes.labelcolor":"#3A4654","axes.prop_cycle":mpl.cycler(color=PALETTE),"figure.dpi":110,"savefig.dpi":200,
        "legend.frameon":False,"axes.titleweight":"bold"})
apply()

def titled(fig, title, subtitle=None, source=None, top=None):
    """Action title (the 'so-what') left-aligned and wrapped, subtitle below, source footnote under the plot."""
    import textwrap
    w=fig.get_figwidth(); h=fig.get_figheight()
    lines=textwrap.wrap(title, width=int(w*8.2)); n=len(lines)
    lh=17.5/72/h                                   # one 14pt line, as a figure fraction
    y=0.99
    fig.text(0.015,y,"\n".join(lines),fontsize=14,fontweight="bold",color=NAVY,ha="left",va="top",linespacing=1.25)
    y-= n*lh+0.012
    if subtitle:
        fig.text(0.015,y,subtitle,fontsize=9.5,color=GREY,ha="left",va="top"); y-=0.012+11/72/h
    fig.subplots_adjust(top=y-0.035)
    if source:
        fig.text(0.015,-0.035,"Source: "+source,fontsize=7.5,color=GREY,ha="left",va="top")
    return fig

def save(fig, path):
    fig.savefig(path, bbox_inches="tight", facecolor="white"); plt.close(fig)

def pct(ax=None, axis="y", decimals=0):
    f=FuncFormatter(lambda v,_: f"{v:.{decimals}f}%")
    (ax or plt.gca()).yaxis.set_major_formatter(f) if axis=="y" else (ax or plt.gca()).xaxis.set_major_formatter(f)

def fmt_num(v, d=1):
    for u,s in ((1e12,"T"),(1e9,"B"),(1e6,"M"),(1e3,"K")):
        if abs(v)>=u: return f"{v/u:.{d}f}{s}"
    return f"{v:.0f}"
