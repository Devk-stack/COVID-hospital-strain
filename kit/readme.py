def charts_md(path):
    import glob,os
    d=os.path.join(os.path.dirname(path),'charts'); fs=sorted(f for f in glob.glob(d+'/*.png') if '2021_' not in f and '2022_' not in f or '2022_01' in f)
    return ''.join(f"![{os.path.basename(f)[3:-4].replace('_',' ') if not os.path.basename(f).startswith('2022') else os.path.basename(f)[11:-4].replace('_',' ')}](charts/{os.path.basename(f)})\n\n" for f in fs)

def write(path,title,answer,findings,recs,method,data_src,files,run,caveat=None,synthetic=False):
    f="\n".join(f"{i}. {x}" for i,x in enumerate(findings,1)); r="\n".join(f"- {x}" for x in recs)
    fl="\n".join(f"| `{a}` | {b} |" for a,b in files)
    cav=f"\n> **Data note:** {caveat}\n" if caveat else ""
    tag="> **Simulated data:** all figures in this project are generated for demonstration and clearly do not describe a real organization.\n" if synthetic else ""
    open(path,"w").write(f"""# {title}

{tag}
## The answer
{answer}

## What we found
{f}

## What we recommend
{r}
{cav}
## How we got there
{method}

**Data:** {data_src}

## What is in this folder
| File | Purpose |
|---|---|
{fl}

## Reproduce
```bash
{run}
```
""")
