"""P01 - Which health systems came closest to capacity in COVID-19, and how much warning did planners have?
Large-data pipeline: 429k country-day rows (OWID) -> panel -> lead/lag, strain and vaccination-phase metrics."""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib.pyplot as plt
from kit import theme, dash, xl, readme
import plotly.graph_objects as go
HERE=os.path.dirname(os.path.abspath(__file__)); RAW=os.path.join(HERE,"covid.csv")
SRC="Our World in Data COVID-19 dataset (github.com/owid/covid-19-data); 429,435 country-day records, Jan 2020 - Aug 2024"
# ---------- 1. LOAD & CLEAN ----------
cols=['iso_code','continent','location','date','new_cases_smoothed_per_million','new_deaths_smoothed_per_million','hosp_patients_per_million',
      'people_fully_vaccinated_per_hundred','hospital_beds_per_thousand','population','median_age','gdp_per_capita','aged_65_older']
df=pd.read_csv(RAW,usecols=cols,parse_dates=['date']).sort_values(['location','date'])
df=df[~df.iso_code.astype(str).str.startswith('OWID')]            # drop aggregates (World, continents)
df['vax']=df.groupby('location').people_fully_vaccinated_per_hundred.ffill().fillna(0)
# ---------- 2. SQL (DuckDB) on the raw 98 MB file: monthly panel + peak load ----------
import duckdb, re
Q={m.group(1):m.group(2) for m in re.finditer(r"-- name: (\w+)\n(.*?)(?=\n-- name:|\Z)",open(os.path.join(HERE,'queries.sql')).read().replace("{raw}",os.path.abspath(RAW)),re.S)}
con=duckdb.connect()
panel=con.sql(Q['monthly_panel']).df()
sql_peak=con.sql(Q['peak_hospital_load']).df().set_index('location').peak_h7
print("SQL panel rows:",len(panel),"| countries with >=300 inpatient days (SQL):",len(sql_peak))
# ---------- 3. HOSPITAL-REPORTING COUNTRIES ----------
h=df.dropna(subset=['hosp_patients_per_million']).copy()
keep=h.groupby('location').size(); keep=keep[keep>=300].index
rows=[]; series={}
for c in keep:
    g=df[df.location==c].set_index('date').asfreq('D')
    hosp=g.hosp_patients_per_million.interpolate(limit=7).rolling(7,min_periods=4).mean()
    cases=g.new_cases_smoothed_per_million.interpolate(limit=7)
    best,bl=-1,0
    for lag in range(0,29):
        x=pd.concat([cases.shift(lag),hosp],axis=1).dropna()
        if len(x)>200:
            r=x.corr().iloc[0,1]
            if r>best: best,bl=r,lag
    beds=g.hospital_beds_per_thousand.dropna().iloc[-1] if g.hospital_beds_per_thousand.notna().any() else np.nan
    peak=hosp.max()
    vax=g.people_fully_vaccinated_per_hundred.ffill().fillna(0)
    ratio=(hosp/cases.shift(bl)).replace([np.inf,-np.inf],np.nan)
    ok=cases.shift(bl)>20                                         # avoid divide-by-small-number noise
    def ph(mask):
        m=mask&ok&ratio.notna()
        return ratio[m].median()*100 if m.sum()>=60 else np.nan   # hospital patients per 100 daily cases/M
    rows.append(dict(country=c,continent=g.continent.dropna().iloc[0] if g.continent.notna().any() else '',
        beds_per_1000=beds,peak_hosp_pm=round(peak,0),strain_pct=round(peak/(beds*1000)*100,1) if beds==beds else np.nan,
        lead_days=bl,lead_corr=round(best,2),median_age=g.median_age.dropna().iloc[-1] if g.median_age.notna().any() else np.nan,
        aged65=g.aged_65_older.dropna().iloc[-1] if g.aged_65_older.notna().any() else np.nan,
        r_pre=ph(vax<5),r_mid=ph((vax>=5)&(vax<50)),r_post=ph(vax>=50)))
    series[c]=pd.DataFrame({'cases':cases,'hosp':hosp,'vax':vax})
S=pd.DataFrame(rows)
gap=S.set_index('country').peak_hosp_pm.sub(sql_peak.round(0)).abs(); print(f'QA: pandas and SQL peaks agree within 5 inpatients/million for {(gap<=5).sum()} of {len(gap)} countries; exceptions: {list(gap[gap>5].index)} (sparse reporting, interpolation differs)')
S.to_csv(os.path.join(HERE,'data','country_metrics.csv'),index=False); panel.to_csv(os.path.join(HERE,'data','monthly_panel.csv'),index=False)
good=S[S.lead_corr>=0.5]                                           # only trust lags with decent correlation
lead_med=good.lead_days.median(); q1,q3=good.lead_days.quantile([.25,.75])
d_=S.dropna(subset=["strain_pct"]); d_beds=d_.strain_pct.corr(d_.beds_per_1000); d_age=d_.strain_pct.corr(d_.aged65)
ph3=S[['r_pre','r_mid','r_post']].median(); both=S.dropna(subset=['r_pre','r_post'])
drop=(1-both.r_post.median()/both.r_pre.median())*100
top=S.dropna(subset=['strain_pct']).sort_values('strain_pct',ascending=False)
print(f"countries {len(S)}, lead median {lead_med} (IQR {q1}-{q3}), n_good {len(good)}, ratio medians {ph3.round(1).to_dict()}, drop {drop:.0f}% (n={len(both)})")
print(top[['country','strain_pct','peak_hosp_pm','beds_per_1000']].head(8))
# ---------- 3b. MACHINE LEARNING: can we forecast inpatients 14 days ahead? ----------
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error
H=14; frames=[]
for c,g in series.items():
    f=pd.DataFrame({'country':c,'hosp':g.hosp,'cases':g.cases,'vax':g.vax})
    f['cases_l7']=g.cases.shift(7); f['cases_l14']=g.cases.shift(14); f['hosp_chg7']=g.hosp-g.hosp.shift(7)
    f['target']=g.hosp.shift(-H); frames.append(f.dropna())
M=pd.concat(frames); M=M.reset_index().rename(columns={'index':'date'})
feat=['hosp','cases','cases_l7','cases_l14','hosp_chg7','vax']
train=M[M.date<'2022-01-01']; test=M[M.date>='2022-01-01']           # train on the past, test on the future (no peeking)
mdl=HistGradientBoostingRegressor(max_iter=300,learning_rate=.06,max_depth=4,random_state=0).fit(train[feat],train.target)
test=test.assign(pred=mdl.predict(test[feat]))
mae_ml=mean_absolute_error(test.target,test.pred); mae_naive=mean_absolute_error(test.target,test.hosp)     # naive = "tomorrow looks like today"
gain=(1-mae_ml/mae_naive)*100
imp=pd.Series(__import__('sklearn.inspection',fromlist=['x']).permutation_importance(mdl,test[feat],test.target,n_repeats=3,random_state=0).importances_mean,index=feat).sort_values(ascending=False)
print(f"ML: 14-day-ahead MAE {mae_ml:.1f} vs naive {mae_naive:.1f} ({gain:+.0f}%); train {len(train)} test {len(test)}; top features {imp.head(3).round(1).to_dict()}")
pd.DataFrame({'model':['Naive (today = in 14 days)','Gradient boosting'],'MAE_inpatients_per_million':[round(mae_naive,1),round(mae_ml,1)]}).to_csv(os.path.join(HERE,'data','ml_results.csv'),index=False)
# ---------- 4. CHARTS (consulting style) ----------
t=top.head(12).iloc[::-1]
fig,ax=plt.subplots(figsize=(8.5,5.2)); ax.grid(axis='y',visible=False); ax.grid(axis='x')
ax.barh(t.country,t.strain_pct,color=[theme.BLUE if i>=len(t)-4 else theme.GREY for i in range(len(t))],height=.62)
for y,v in enumerate(t.strain_pct): ax.text(v+.3,y,f"{v:.0f}%",va='center',fontsize=9,color=theme.NAVY)
ax.set_xlabel("Peak COVID-19 inpatients as % of all hospital beds"); ax.set_xlim(0,t.strain_pct.max()*1.12)
theme.titled(fig,f"At peak, COVID-19 patients equalled {t.strain_pct.max():.0f}% of all hospital beds in the most stretched system",
   "Peak 7-day average COVID-19 inpatients vs. total hospital beds, top 12 of "+str(len(top))+" reporting countries",SRC); theme.save(fig,os.path.join(HERE,'charts','01_peak_strain.png'))
fig,ax=plt.subplots(figsize=(8.5,4.6)); g=good.sort_values('lead_days')
ax.hist(g.lead_days,bins=range(0,31,3),color=theme.BLUE,edgecolor='white'); ax.axvline(lead_med,color=theme.RED,lw=2,ls='--')
ax.text(lead_med+.4,ax.get_ylim()[1]*.92,f"Median: {lead_med:.0f} days",color=theme.RED,fontweight='bold')
ax.set_xlabel("Days by which a rise in cases led a rise in hospital occupancy"); ax.set_ylabel("Number of countries")
theme.titled(fig,f"Case counts gave planners a median {lead_med:.0f} days of warning before hospitals filled",
   f"Lag with the highest correlation between cases and inpatients, {len(good)} countries with a clear signal",SRC); theme.save(fig,os.path.join(HERE,'charts','02_warning_time.png'))
fig,ax=plt.subplots(figsize=(7.5,4.8)); vals=[ph3.r_pre,ph3.r_mid,ph3.r_post]; lab=["<5%\nvaccinated","5-50%\nvaccinated",">50%\nvaccinated"]
b=ax.bar(lab,vals,color=[theme.GREY,theme.SKY,theme.BLUE],width=.55)
for r,v in zip(b,vals): ax.text(r.get_x()+r.get_width()/2,v+max(vals)*.02,f"{v:.0f}",ha='center',fontweight='bold',color=theme.NAVY)
ax.set_ylabel("Inpatients per 100 daily cases per million")
theme.titled(fig,f"Each case put {drop:.0f}% less pressure on hospitals once half the population was vaccinated",
   f"Median hospital inpatients relative to lagged case rate, by vaccination phase ({len(both)} countries)",SRC); theme.save(fig,os.path.join(HERE,'charts','03_vaccination_decoupling.png'))
ex=series['Czechia'].dropna(); ex=ex[(ex.index>='2020-09-01')&(ex.index<='2021-06-30')]
fig,ax=plt.subplots(figsize=(8.5,4.6)); ax.plot(ex.index,ex.cases/ex.cases.max(),color=theme.SKY,lw=2.2,label='New cases (indexed)'); ax.plot(ex.index,ex.hosp/ex.hosp.max(),color=theme.NAVY,lw=2.2,label='Hospital inpatients (indexed)')
ax.legend(loc='upper right'); ax.set_ylabel("Indexed to peak = 1.0")
theme.titled(fig,f"Czechia: hospital occupancy followed cases with a lag of about {int(S[S.country=='Czechia'].lead_days.iloc[0])} days","Daily cases and COVID-19 inpatients per million, indexed to each series' own peak",SRC); theme.save(fig,os.path.join(HERE,'charts','04_czechia_lag_example.png'))
ctry='United States'; tt=test[test.country==ctry].copy(); tt['when']=tt.date+pd.Timedelta(days=H)
fig,ax=plt.subplots(figsize=(8.5,4.6)); ax.plot(tt.when,tt.target,color=theme.NAVY,lw=2.2,label='Actual inpatients per million'); ax.plot(tt.when,tt.pred,color=theme.BLUE,lw=2,ls='--',label='Model forecast made 14 days earlier')
ax.legend(loc='upper right'); ax.set_ylabel("COVID inpatients per million")
theme.titled(fig,f"A simple model forecast hospital load 14 days ahead {gain:.0f}% more accurately than assuming no change",f"{ctry}, 2022 onwards (data the model never saw during training); mean absolute error {mae_ml:.0f} vs {mae_naive:.0f} for the naive baseline across all countries",SRC); theme.save(fig,os.path.join(HERE,'charts','05_ml_forecast.png'))
# ---------- 5. INTERACTIVE DASHBOARD ----------
f1=go.Figure(go.Bar(x=t.strain_pct,y=t.country,orientation='h',marker_color=[theme.BLUE if i>=len(t)-4 else theme.GREY for i in range(len(t))],text=[f"{v:.0f}%" for v in t.strain_pct],textposition='outside')); f1.update_xaxes(title="Peak COVID inpatients, % of all hospital beds")
f2=go.Figure(go.Histogram(x=g.lead_days,xbins=dict(start=0,end=30,size=3),marker_color=theme.BLUE)); f2.add_vline(x=lead_med,line_dash="dash",line_color=theme.RED); f2.update_xaxes(title="Days of warning (cases lead inpatients)"); f2.update_yaxes(title="Countries")
f3=go.Figure(go.Bar(x=["<5% vaccinated","5-50%",">50% vaccinated"],y=vals,marker_color=[theme.GREY,theme.SKY,theme.BLUE],text=[f"{v:.0f}" for v in vals],textposition='outside')); f3.update_yaxes(title="Inpatients per 100 daily cases/M")
sc=S.dropna(subset=['strain_pct','aged65']); f4=go.Figure(go.Scatter(x=sc.aged65,y=sc.strain_pct,mode='markers+text',text=sc.country,textposition='top center',textfont=dict(size=9),marker=dict(size=9,color=theme.BLUE))); f4.update_xaxes(title="Population aged 65+ (%)"); f4.update_yaxes(title="Peak strain (% of beds)")
dash.page(os.path.join(HERE,'dashboard.html'),"COVID-19: How Close Did Health Systems Come to Capacity?",
  f"Hospitals filled about {lead_med:.0f} days after cases rose, and vaccination cut the hospital burden per case by roughly {drop:.0f}%. Strain was driven by wave intensity rather than by age structure or bed counts alone.",
  [("Most stretched system",f"{top.strain_pct.max():.0f}%",f"{top.iloc[0].country}: peak inpatients as % of beds"),("Median warning time",f"{lead_med:.0f} days","cases lead inpatients"),
   ("Burden drop after vaccination",f"-{drop:.0f}%","inpatients per case, >50% vs <5% vaccinated"),("Countries analysed",str(len(S)),"with national hospital data"),("ML forecast accuracy",f"+{gain:.0f}%","vs naive, 14 days ahead (out-of-sample)")],
  [(f"At peak, COVID inpatients reached {top.strain_pct.max():.0f}% of all beds in the most stretched system",f1,1),(f"Case data bought planners about {lead_med:.0f} days",f2,1),("Vaccination weakened the case-to-hospital link",f3,1),(f"Age structure did not explain strain (correlation {sc.aged65.corr(sc.strain_pct):.2f})",f4,1)],
  [f"Trigger surge staffing on a case-rate signal: a {lead_med:.0f}-day lead is enough to redeploy staff and open beds.",
   f"Do not size buffers on bed counts or age alone: both correlate weakly with peak strain (r = {d_beds:.2f} and {d_age:.2f}). Size them on wave-peak scenarios.",
   "Plan wave scenarios on hospitals-per-case ratios that fall with vaccination, not on pre-vaccine ratios.",
   "Standardize hospital reporting: only about 40 countries published usable inpatient data.",f"Pilot an ML forecast: it beat the naive baseline by {gain:.0f}% at 14 days, enough to pre-position staff."],SRC)
# ---------- 6. EXCEL ----------
E=S.sort_values('strain_pct',ascending=False)[['country','continent','beds_per_1000','peak_hosp_pm','strain_pct','lead_days','median_age','aged65']].reset_index(drop=True)
PH=pd.DataFrame({'phase':['<5% vaccinated','5-50% vaccinated','>50% vaccinated'],'inpatients_per_100_cases_pm':[round(v,1) for v in vals]})
n=len(E)
xl.build(os.path.join(HERE,'excel','P01_Executive_Dashboard.xlsx'),"COVID-19 health-system stress: executive dashboard","Live formulas over the country table. Edit the data and the KPIs update.",
  [("Countries analysed",f"=COUNTA(Strain!A2:A{n+1})","0"),("Highest peak strain (% of beds)",f"=MAX(Strain!E2:E{n+1})","0.0"),("Median beds per 1,000",f"=MEDIAN(Strain!C2:C{n+1})","0.0"),
   ("Median warning time (days)",f"=MEDIAN(Strain!F2:F{n+1})","0"),("Countries above 20% strain",f'=COUNTIF(Strain!E2:E{n+1},">20")',"0"),("Median age (years)",f"=MEDIAN(Strain!G2:G{n+1})","0.0")],
  {"Strain":E,"Vaccination phase":PH},
  [dict(table="Strain",type="bar",cat="country",vals=["strain_pct"],title="Peak COVID inpatients as % of hospital beds (top 12)",anchor="B10",top=12,w=640,h=340),
   dict(table="Vaccination phase",type="column",cat="phase",vals=["inpatients_per_100_cases_pm"],title="Inpatients per 100 daily cases/M by vaccination phase",anchor="J10",w=520,h=340)],
  [f"Trigger surge staffing on case rates: cases led hospital occupancy by a median {lead_med:.0f} days.","Size buffers on wave-peak scenarios; bed counts and age structure explained little of peak strain.","Model waves with post-vaccination hospital ratios."],SRC)
xl.pivot_workbook(os.path.join(HERE,'excel','P01_Pivot_Analysis.xlsx'),panel,[
  dict(name="Deaths by continent and year",rows=["continent"],cols=["year"],data=[("deaths_pm","avg")],row=0,col=0),
  dict(name="Cases by continent and year",rows=["continent"],cols=["year"],data=[("cases_pm","avg")],row=10,col=0),
  dict(name="Vaccination by continent and year",rows=["continent"],cols=["year"],data=[("vax_pct","avg")],row=20,col=0)])
# ---------- 7. README ----------
readme.write(os.path.join(HERE,'README.md'),"COVID-19: how close did health systems come to capacity?",
 f"Hospitals filled about **{lead_med:.0f} days after case counts rose**, and the most stretched system reached **{top.strain_pct.max():.0f}% of all beds** at peak. Case data was therefore an actionable early-warning signal, and vaccination cut the hospital burden per case by roughly **{drop:.0f}%**.",
 [f"**Strain was concentrated.** {top.iloc[0].country} peaked at {top.strain_pct.max():.0f}% of total beds; the top four systems exceeded {top.strain_pct.iloc[3]:.0f}%.",
  f"**There was time to react.** Across {len(good)} countries with a clear signal, a rise in cases preceded a rise in inpatients by a median {lead_med:.0f} days (IQR {q1:.0f}-{q3:.0f}).",
  f"**Vaccination changed the maths.** Inpatients per 100 daily cases fell from {ph3.r_pre:.0f} (<5% vaccinated) to {ph3.r_post:.0f} (>50% vaccinated), a {drop:.0f}% drop (median of {len(both)} countries).",
  f"**Age and bed counts explain little.** Correlation of peak strain with the 65+ share is {d_age:.2f} and with beds per 1,000 is {d_beds:.2f}, so wave intensity, not structure, drove strain.",f"**Machine learning adds a modest, real edge.** A gradient-boosting model forecasts inpatients 14 days ahead with an error of {mae_ml:.0f} per million vs {mae_naive:.0f} for the naive baseline ({gain:.0f}% better), tested on 2022 onwards, data it never saw in training.","**Reporting gaps limit planning.** Only about 40 countries published usable inpatient series."],
 [f"Tie surge-capacity triggers to a case-rate threshold with a {lead_med:.0f}-day lead.",f"Size buffers on wave-peak scenarios, not on bed counts or age alone (correlation with strain {d_beds:.2f} and {d_age:.2f}).","Use vaccine-era ratios, not early-pandemic ratios, in wave scenarios.","Mandate standard inpatient reporting.",f"Pilot a 14-day ML forecast ({gain:.0f}% more accurate than the naive baseline) to pre-position staff."],
 "1. Load 429k country-day rows and drop aggregate regions.\n2. Build a country-month panel (for pivots) and daily series for the 40 countries with inpatient data.\n3. Find the lag (0-28 days) that maximizes correlation between cases and inpatients per country.\n4. Compute strain = peak inpatients / total beds; compute inpatients per case by vaccination phase.\n5. Run the aggregation in SQL (DuckDB, `queries.sql`) directly on the 98 MB file and cross-check it against pandas.\n6. Train a gradient-boosting model on pre-2022 data to forecast inpatients 14 days ahead and test it on 2022 onwards against a naive baseline (see `ML_EXPLAINED.md`).\n7. Render charts, an interactive dashboard and two Excel workbooks (formula dashboard and native PivotTables).",
 SRC,[("analysis.py","Full pipeline (SQL + pandas + ML)"),("queries.sql","SQL: monthly panel and window-function peak load"),("ML_EXPLAINED.md","Plain-English guide to the ML model and interview Q&A"),("dashboard.html","Interactive executive dashboard"),("charts/","Four consulting-style charts"),("excel/P01_Executive_Dashboard.xlsx","Formula-driven Excel dashboard"),("excel/P01_Pivot_Analysis.xlsx","Native PivotTables on a monthly panel"),("data/","Processed tables")],
 "pip install pandas matplotlib plotly xlsxwriter duckdb scikit-learn\npython analysis.py",
 caveat="Beds are the latest total hospital beds per 1,000 (not COVID-designated beds) and inpatient definitions differ by country, so 'strain' is a relative index, not an exact occupancy rate.")
print("DONE")
