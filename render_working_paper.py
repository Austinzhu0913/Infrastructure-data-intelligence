"""Render the versioned working paper as a searchable, paginated PDF."""
import argparse
from html import escape
from pathlib import Path
import re
from urllib.parse import urljoin

ROOT=Path(__file__).resolve().parent
BASE="https://github.com/Austinzhu0913/Infrastructure-data-intelligence/blob/main/docs/"
PAPER=ROOT/"docs/working-paper.md"

def inline(text):
    # Convert the limited inline Markdown used by the versioned paper.
    text=text.replace("β","beta").replace("−","-")
    result=[];pos=0
    pattern=r"\[([^\]]+)\]\(([^)]+)\)|\*\*([^*]+)\*\*|\*([^*]+)\*|`([^`]+)`"
    for m in re.finditer(pattern,text):
        result.append(escape(text[pos:m.start()]))
        if m[1] is not None:
            href=urljoin(BASE,m[2])
            if not href.startswith("https://"):raise ValueError("Unsupported link")
            result.append('<link href="'+escape(href,quote=True)+'" color="#185a78">'+escape(m[1])+"</link>")
        elif m[3] is not None:result.append("<b>"+escape(m[3])+"</b>")
        elif m[4] is not None:result.append("<i>"+escape(m[4])+"</i>")
        else:result.append('<font face="Courier" size="8">'+escape(m[5])+"</font>")
        pos=m.end()
    result.append(escape(text[pos:]))
    return "".join(result)

def render(output):
    from reportlab import rl_config
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
    from svglib.svglib import svg2rlg
    rl_config.invariant=1
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    doc=SimpleDocTemplate(str(output),pagesize=A4,leftMargin=51,rightMargin=51,topMargin=53,bottomMargin=50,
        title="From Commitment to First Reported Disbursement",subject="Working Paper v0.2",author="",pageCompression=1)
    width=A4[0]-102
    ink=colors.HexColor("#182534");blue=colors.HexColor("#164f64")
    styles={
        "title":ParagraphStyle("title",fontName="Helvetica-Bold",fontSize=23,leading=28,textColor=ink,spaceAfter=13,keepWithNext=True),
        "h2":ParagraphStyle("h2",fontName="Helvetica-Bold",fontSize=14,leading=18,textColor=blue,spaceBefore=14,spaceAfter=7,keepWithNext=True),
        "h3":ParagraphStyle("h3",fontName="Helvetica-Bold",fontSize=11.5,leading=15,textColor=blue,spaceBefore=10,spaceAfter=5,keepWithNext=True),
        "body":ParagraphStyle("body",fontName="Times-Roman",fontSize=11,leading=15.1,textColor=ink,spaceAfter=7,allowWidows=0,allowOrphans=0),
        "meta":ParagraphStyle("meta",fontName="Helvetica",fontSize=10,leading=14,textColor=blue,spaceAfter=9),
        "caption":ParagraphStyle("caption",fontName="Helvetica",fontSize=8.5,leading=11.5,textColor=colors.HexColor("#465767"),spaceAfter=9),
        "cell":ParagraphStyle("cell",fontName="Helvetica",fontSize=8,leading=10.3,textColor=ink,splitLongWords=True),
        "head":ParagraphStyle("head",fontName="Helvetica-Bold",fontSize=8,leading=10.3,textColor=colors.white,splitLongWords=True),
        "code":ParagraphStyle("code",fontName="Courier",fontSize=9,leading=12,textColor=ink,backColor=colors.HexColor("#eef3f5"),spaceAfter=8),
    }
    story=[];lines=PAPER.read_text(encoding="utf-8").splitlines();i=0;tables=0;figures=0
    def para(s,kind="body"):return Paragraph(inline(s),styles[kind])
    while i<len(lines):
        s=lines[i].strip()
        if not s:i+=1;continue
        if s.startswith("|"):
            block=[]
            while i<len(lines) and lines[i].strip().startswith("|"):
                block.append([x.strip() for x in lines[i].strip().strip("|").split("|")]);i+=1
            if len(block)<3 or not all(re.fullmatch(r":?-+:?",x) for x in block[1]):raise ValueError("Invalid table")
            rows=[block[0]]+block[2:];n=len(rows[0])
            if not all(len(r)==n for r in rows):raise ValueError("Ragged table")
            if n==2:weights=[.44,.56]
            elif n==5:weights=[.25,.085,.10,.2825,.2825]
            elif n==6:weights=[.26,.16,.16,.17,.13,.12]
            elif n==7:weights=[.20,.13,.13,.13,.13,.13,.15]
            else:weights=[1/n]*n
            tab=Table([[para(v,"head" if j==0 else "cell") for v in row] for j,row in enumerate(rows)],
                colWidths=[width*w/sum(weights) for w in weights],repeatRows=1,hAlign="LEFT")
            tab.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),blue),("VALIGN",(0,0),(-1,-1),"TOP"),
                ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#eff4f6")]),
                ("LINEBELOW",(0,-1),(-1,-1),.5,colors.HexColor("#9ab0ba")),
                ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),
                ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]))
            # The tables are short; avoid splitting their caption away.
            bundle=[tab,Spacer(1,5)]
            j=i
            while j<len(lines) and not lines[j].strip():j+=1
            if j<len(lines) and lines[j].startswith("Table "):
                bundle.append(para(lines[j],"caption"));i=j+1
            story.append(KeepTogether(bundle));tables+=1;continue
        if s.startswith("!["):
            match=re.fullmatch(r"!\[[^\]]+\]\(([^)]+)\)",s)
            if not match:raise ValueError("Invalid figure")
            path=(PAPER.parent/match[1]).resolve()
            if path!=ROOT/"assets/adb_survival.svg":raise ValueError("Unexpected figure")
            drawing=svg2rlg(str(path));factor=width/drawing.width
            drawing.scale(factor,factor);drawing.width*=factor;drawing.height*=factor
            bundle=[drawing,Spacer(1,5)];j=i+1
            while j<len(lines) and not lines[j].strip():j+=1
            if j<len(lines) and lines[j].startswith("Figure "):
                bundle.append(para(lines[j],"caption"));i=j+1
            else:i+=1
            story.append(KeepTogether(bundle));figures+=1;continue
        if s.startswith("```"):
            buf=[];i+=1
            while i<len(lines) and not lines[i].startswith("```"):buf.append(lines[i]);i+=1
            if i==len(lines):raise ValueError("Unclosed code block")
            story.extend(para(v,"code") for v in buf);i+=1;continue
        if s.startswith("# "):story.append(para(s[2:],"title"))
        elif s.startswith("## "):story.append(para(s[3:],"h2"))
        elif s.startswith("### "):story.append(para(s[4:],"h3"))
        elif s.startswith("**Working paper"):story.append(para(s,"meta"))
        elif s.startswith(("Table ","Figure ")):story.append(para(s,"caption"))
        elif s.startswith("- "):story.append(para("• "+s[2:]))
        else:story.append(para(s))
        i+=1
    if tables!=8 or figures!=1:raise ValueError(f"Unexpected structure: {tables} tables, {figures} figures")
    def footer(canvas,doc):
        w,h=A4
        canvas.setStrokeColor(colors.HexColor("#b9c9d0"));canvas.line(51,35,w-51,35)
        canvas.setFont("Helvetica",8);canvas.setFillColor(colors.HexColor("#465767"))
        canvas.drawString(51,23,"Development Finance | Working Paper v0.2")
        canvas.drawRightString(w-51,23,str(doc.page))
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return output

def verify(path):
    from pypdf import PdfReader
    p=PdfReader(str(path));text=" ".join(page.extract_text() for page in p.pages)
    for needle in ("49.91%","369 days","1.303","References","Reproducibility","Working Paper v0.2"):
        if needle not in text:raise ValueError(f"Missing PDF text: {needle}")
    if "AI-assisted" in text or not 5<=len(p.pages)<=20:raise ValueError("Unexpected PDF presentation")
    print(f"Verified searchable PDF: {len(p.pages)} pages, {Path(path).stat().st_size} bytes")

if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--output",default=str(ROOT/"docs/working-paper.pdf"));args=a.parse_args()
    verify(render(args.output))
