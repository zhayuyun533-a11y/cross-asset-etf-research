#!/usr/bin/env python3
"""Render the fixed historical research narrative from a verified Stage 9 run.

Uses only the standard library. It refuses synthetic or different historical
samples because the accompanying interpretation is specific to this account.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import html
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
TITLE = 'Dynamic Portfolio Risk Management and Momentum Strategies across Market Regimes'
ORDER = ('E', 'F', 'C', 'M')
COLORS = {'E': '#5b6770', 'F': '#2563a8', 'C': '#147d75', 'M': '#8054ad'}


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as handle:
        return list(csv.DictReader(handle))


def number(row, name):
    value = float(row[name])
    if not math.isfinite(value):
        raise ValueError(f'Non-finite {name} in a required summary')
    return value


def pct(value):
    return f'{100 * float(value):.2f}%'.replace('-', '−')


def table(headers, rows):
    return '\n'.join(['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join(['---'] * len(headers)) + ' |', *['| ' + ' | '.join(map(str, row)) + ' |' for row in rows]])


def substitute(text, name, content):
    pattern = rf'<!-- {name}:START -->.*?<!-- {name}:END -->'
    replacement = f'<!-- {name}:START -->\n{content}\n<!-- {name}:END -->'
    if not re.search(pattern, text, re.S):
        raise ValueError(f'Missing report block: {name}')
    return re.sub(pattern, lambda _: replacement, text, flags=re.S)


def inline(text):
    escaped = html.escape(text)
    escaped = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', r'<img src="\2" alt="\1" loading="lazy">', escaped)
    escaped = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', escaped)
    escaped = re.sub(r'`([^`]+)`', r'<code>\1</code>', escaped)
    escaped = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', escaped)
    escaped = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'<em>\1</em>', escaped)
    return escaped


def markdown_html(text):
    lines = text.splitlines()
    rendered, paragraph = [], []
    i = 0

    def flush():
        if paragraph:
            rendered.append('<p>' + inline(' '.join(paragraph)) + '</p>')
            paragraph.clear()

    while i < len(lines):
        line = lines[i]
        if line.startswith('<!--'):
            flush(); i += 1; continue
        if line.startswith('```'):
            flush(); block = []; i += 1
            while i < len(lines) and not lines[i].startswith('```'):
                block.append(lines[i]); i += 1
            rendered.append('<pre><code>' + html.escape('\n'.join(block)) + '</code></pre>')
            i += 1; continue
        if line.startswith('|') and i + 1 < len(lines) and re.match(r'\|[\s:|\-]+\|$', lines[i + 1]):
            flush()
            cells = lambda x: [s.strip() for s in x.strip().strip('|').split('|')]
            header = cells(line); i += 2; body = []
            while i < len(lines) and lines[i].startswith('|'):
                body.append(cells(lines[i])); i += 1
            rendered.append('<div class="table-scroll"><table><thead><tr>' + ''.join('<th>' + inline(c) + '</th>' for c in header) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join('<td>' + inline(c) + '</td>' for c in row) + '</tr>' for row in body) + '</tbody></table></div>')
            continue
        if line.startswith('#'):
            flush(); level = len(line) - len(line.lstrip('#')); title = line[level:].strip()
            anchor = re.sub(r'[^\w\- ]', '', title.lower()).replace(' ', '-')
            rendered.append(f'<h{level} id="{anchor}">{inline(title)}</h{level}>')
        elif line.startswith('- '):
            flush(); entries = []
            while i < len(lines) and lines[i].startswith('- '):
                entries.append('<li>' + inline(lines[i][2:]) + '</li>'); i += 1
            rendered.append('<ul>' + ''.join(entries) + '</ul>'); continue
        elif not line.strip():
            flush()
        else:
            paragraph.append(line.strip())
        i += 1
    flush()
    return '\n'.join(rendered)


CSS = '''
:root{color-scheme:light;--ink:#173342;--muted:#4c6570;--line:#d6e0e4;--accent:#147d75}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#f4f6f7;color:var(--ink);font:16px/1.7 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}main{max-width:1030px;margin:28px auto;padding:42px 50px 60px;background:#fff;border-top:7px solid var(--accent);box-shadow:0 8px 32px #1733420a}h1,h2,h3{line-height:1.2;color:#143544;overflow-wrap:anywhere}h1{font-size:clamp(26px,4.2vw,42px);letter-spacing:-.025em;margin:0 0 18px}h2{margin:42px 0 15px;font-size:25px;scroll-margin-top:20px}h3{font-size:19px;margin:27px 0 10px}p{margin:13px 0}a{color:#146e9e;text-decoration-thickness:.08em;text-underline-offset:.15em}strong{font-weight:650}li{margin:7px 0}.table-scroll{overflow-x:auto;margin:19px 0 24px;border:1px solid var(--line);border-radius:4px}table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.5}th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:12px;letter-spacing:.02em;background:#eaf1f3;color:#224856}tr:last-child td{border-bottom:0}tbody tr:nth-child(even){background:#f8fafb}img{display:block;width:100%;height:auto;margin:24px 0}pre{padding:16px;background:#eef3f5;border-radius:4px;overflow-x:auto;font-size:13px;line-height:1.6}code{background:#edf3f5;padding:.1em .3em;border-radius:3px;font-size:.88em}pre code{padding:0;background:none}nav{font-size:13px;color:var(--muted);border-bottom:1px solid var(--line);padding-bottom:14px;margin-bottom:25px}.report-foot{font-size:12px;color:var(--muted);border-top:1px solid var(--line);margin-top:40px;padding-top:15px}body.executive main{max-width:1050px}body.executive h1{font-size:29px}body.executive p{font-size:14px;line-height:1.55}body.executive table{font-size:12px}body.executive th,body.executive td{padding:7px 9px}
@media(max-width:700px){main{margin:0;padding:25px 18px 40px;box-shadow:none}h2{font-size:22px}table{font-size:13px;min-width:550px}body.executive table{min-width:530px}nav{line-height:1.8}}
@page{size:A4;margin:15mm 15mm 16mm}@media print{body{background:white;font-size:10pt;line-height:1.55}main{max-width:none;margin:0;padding:0;border:0;box-shadow:none}h1{font-size:25pt}h2{font-size:16pt;margin:23px 0 10px;break-after:avoid}h3{break-after:avoid}p,li{orphans:3;widows:3}nav{display:none}.table-scroll{overflow:visible;break-inside:avoid;margin:12px 0}table{font-size:8.3pt;min-width:0}th,td{padding:6px 7px}thead{display:table-header-group}tr{break-inside:avoid}img{break-inside:avoid;max-height:160mm}pre{white-space:pre-wrap;overflow-wrap:anywhere;break-inside:avoid}.report-foot{font-size:8pt}body.executive main{padding:0}body.executive h1{font-size:21pt;margin-bottom:10px}body.executive p{font-size:9.2pt;line-height:1.43;margin:9px 0}body.executive table{font-size:8.5pt}body.executive td,body.executive th{padding:5px 6px}body.executive .report-foot{display:none}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
'''


def page(markdown, executive=False):
    return '<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="Historical risk–return trade-offs of six cross-asset ETFs, cash allocation and absolute momentum."><title>' + html.escape(('Executive Summary | ' if executive else '') + TITLE) + '</title><style>' + CSS + '</style></head><body class="' + ('executive' if executive else 'research') + '"><main><nav><a href="../README.md">Project</a> &nbsp;·&nbsp; <a href="research-report.md">Report (Markdown)</a> &nbsp;·&nbsp; <a href="research-report.pdf">Report PDF</a> &nbsp;·&nbsp; <a href="executive-summary.md">Summary (Markdown)</a> &nbsp;·&nbsp; <a href="executive-summary.pdf">Summary PDF</a></nav>' + markdown_html(markdown) + '<div class="report-foot">Research report · v1.0.0. Historical simulations do not establish future performance. The report manifest binds the displayed tables to the selected formal run.</div></main></body></html>\n'


def overview_svg(performance, tail):
    blocks = []
    panels = [('CAGR', 'Compound annual return', .07), ('MDD', 'Maximum drawdown magnitude', .40), ('ES', '95% daily Expected Shortfall', .022)]
    for panel, (key, label, maximum) in enumerate(panels):
        x = 30 + panel * 300
        blocks.append(f'<text x="{x}" y="38" font-size="16" font-weight="600">{label}</text>')
        for i, strategy in enumerate(ORDER):
            value = abs(float(tail[strategy]['ES'] if key == 'ES' else performance[strategy][key]))
            y = 66 + i * 45
            blocks += [f'<text x="{x}" y="{y + 14}" font-size="14" font-weight="600">{strategy}</text>', f'<rect x="{x + 27}" y="{y}" width="190" height="20" rx="3" fill="#eaf0f2"/>', f'<rect x="{x + 27}" y="{y}" width="{190 * value / maximum:.3f}" height="20" rx="3" fill="{COLORS[strategy]}"/>', f'<text x="{x + 225}" y="{y + 14}" font-size="12">{pct(value)}</text>']
        blocks.append(f'<text x="{x}" y="265" font-size="11" fill="#536c77">Scale: 0 to {pct(maximum)}; historical account</text>')
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 930 300" role="img" aria-label="Four portfolios compared on CAGR, maximum drawdown and daily 95 percent Expected Shortfall"><rect width="930" height="300" rx="8" fill="#f5f8f9"/><g fill="#173342" font-family="Arial,sans-serif">' + ''.join(blocks) + '</g></svg>\n'


def render(results: Path, docs: Path):
    run_manifest=json.loads((results/'manifest.json').read_text())
    expected_archives={'phase7':'b9e4399c6d3fa1d6383fb9e040fe18f6d8a7a0bb34cff9fc01cada1331aa6aca','phase8':'a42e91b5b8e7a9634395d0d8efc42803c80e0230810d1b6314412fd16f2ed54a'}
    if run_manifest.get('input_kind')!='historical' or any(run_manifest.get('source',{}).get(name,{}).get('sha256')!=digest for name,digest in expected_archives.items()):
        raise ValueError('The fixed narrative requires the original linked historical Stage 7/8 archives')
    needed=['performance.csv','tail_summary.csv','same_day_summary.csv','same_day_floor.csv','regime_tail.csv']
    for name in needed:
        if sha256((results/name).read_bytes()).hexdigest()!=run_manifest.get('output_hashes',{}).get(name):
            raise ValueError('Result fingerprint mismatch: '+name)
    if sha256((results/'verification.json').read_bytes()).hexdigest()!=run_manifest.get('verification_sha256'):
        raise ValueError('Verification fingerprint mismatch')
    performance_rows = read_csv(results / 'performance.csv')
    performance = {r['Strategy']: r for r in performance_rows}
    if len(performance_rows) != 4 or set(performance) != set(ORDER):
        raise ValueError('The fixed historical report requires exactly four E/F/C/M accounts')
    for row in performance_rows:
        if not row['FirstClose'].startswith('2008-01-02') or not row['LastClose'].startswith('2025-12-31') or int(float(row['NReturns'])) != 4528:
            raise ValueError('This narrative is only for the frozen 2008–2025 historical account; synthetic and other samples require their own interpretation')
    tails = read_csv(results / 'tail_summary.csv')
    lookup = {(r['Strategy'], r['Window'], int(r['Level'])): r for r in tails}
    if len(lookup) != 32 or len(tails) != 32:
        raise ValueError('Expected 4 portfolios × 4 historical windows × 2 levels')
    for r in tails:
        if r['Status'] not in ('ok', 'limited_lt20') or number(r, 'ES') + 1e-12 < number(r, 'VaR'):
            raise ValueError('Invalid required historical tail summary')
    verification = json.loads((results / 'verification.json').read_text())
    status = verification.get('status', verification.get('verification', {}).get('status', 'not_verified'))
    passed = str(status).lower() in ('passed', 'pass', 'ok')
    if not passed:
        raise ValueError('Formal verification must pass before this fixed report is rendered')
    if verification.get('native_stata') not in ('passed', 'ok', 'completed', True):
        raise ValueError('The full historical report requires a verified native Stata run')
    p95 = {s: lookup[(s, 'full_sample', 95)] for s in ORDER}
    main = table(['Portfolio','Terminal wealth','CAGR','Maximum drawdown','95% VaR','95% ES'], [[s, f"${number(performance[s], 'EndUSD'):,.2f}", pct(number(performance[s], 'CAGR')), pct(number(performance[s], 'MDD')), pct(number(p95[s], 'VaR')), pct(number(p95[s], 'ES'))] for s in ORDER])
    tail99 = table(['Portfolio','99% VaR','99% ES'], [[s,pct(number(lookup[s,'full_sample',99], 'VaR')),pct(number(lookup[s,'full_sample',99], 'ES'))] for s in ORDER])
    windows = [('development','2008–2015'),('validation','2016–2020'),('holdout','2021–2025')]
    segments = table(['Historical segment','F 95% ES','M 95% ES','Effective 5% tail weight'], [[label, pct(number(lookup['F',w,95], 'ES')), pct(number(lookup['M',w,95], 'ES')), f"{number(lookup['M',w,95], 'TailWeight'):.2f}"] for w,label in windows])
    same = read_csv(results / 'same_day_summary.csv')
    same_lookup = {(r['AnchorStrategy'],int(r['Level']),r['Strategy']):r for r in same}
    same_table = table(['95% tail dates chosen by','E mean loss','F mean loss','C mean loss','M mean loss','Effective days'], [[s,*[pct(number(same_lookup[s,95,t], 'MeanLoss')) for t in ORDER],f"{number(same_lookup[s,95,'E'],'TailWeight'):.2f}"] for s in ORDER])
    same_table += '\n\nThese are anchor-conditional losses on identical weighted dates, not four independently selected ES estimates. A separate complete-day sensitivity uses floor[N(1−p)] dates, with earlier dates breaking equal-loss ties. Its results are saved in same_day_floor.csv; that rounded event sample is not substituted for exact weighted ES.'
    regime_path = results / 'regime_tail.csv'
    if regime_path.exists():
        regimes = read_csv(regime_path)
        def cell(row, col):
            return 'suppressed' if row['Status'] == 'suppressed_lt5' else pct(number(row,col))
        regimes_table = table(['State','Portfolio','Level','N','Tail weight','VaR','ES','Status'], [[r['Window'],r['Strategy'],r['Level']+'%',r['N'],f"{float(r['TailWeight']):.2f}",cell(r,'VaR'),cell(r,'ES'),r['Status']] for r in regimes])
        regimes_table += '\n\nWeak and High use prior information; RealisedLoss is retrospective. Limited or suppressed tails should not be used to rank protection with confidence.'
    else:
        raise ValueError('Regime tail results are required for the complete report')
    verification_text = ('The selected fresh run records **' + str(status) + '** formal verification using native Stata ' + str(verification.get('stata_version', '')) + '. It recalculates **' + str(verification.get('scalar_checks', 0)) + ' core VaR/ES scalar estimates**, **' + str(verification.get('all_tail_scalar_checks', 0)) + ' tail estimates including regime groups**, and **' + str(verification.get('daily_return_checks', 0)) + ' daily return values**. The maximum absolute Python–Stata tail discrepancy is ' + format(float(verification.get('max_abs_tail_error', 0)), '.3g') + ' in decimal-return units. Same-day conditional averages and independent performance calculations also pass reconciliation. The exploratory reference is separately checked at its saved precision; it is not reused as a formal calculation. The report manifest hashes the exact selected input tables and generated outputs.')
    for path in [ROOT/'README.md', docs/'research-report.md', docs/'executive-summary.md']:
        content = substitute(path.read_text(), 'RESULTS', main)
        if path.name == 'research-report.md':
            for name, block in [('TAIL99',tail99),('SEGMENTS',segments),('SAMEDAY',same_table),('REGIMES',regimes_table),('VERIFICATION',verification_text)]:
                content = substitute(content,name,block)
        path.write_text(content,encoding='utf-8')
    for stem in ['research-report','executive-summary']:
        (docs/(stem+'.html')).write_text(page((docs/(stem+'.md')).read_text(), executive=stem=='executive-summary'),encoding='utf-8')
    assets=docs/'assets';assets.mkdir(exist_ok=True)
    (assets/'tail-risk-overview.svg').write_text(overview_svg(performance,p95),encoding='utf-8')
    inputs=['manifest.json','performance.csv','tail_summary.csv','same_day_summary.csv','same_day_floor.csv','regime_tail.csv','verification.json']
    outputs=['research-report.md','research-report.html','executive-summary.md','executive-summary.html','assets/tail-risk-overview.svg']
    manifest={'title':TITLE,'sample':'600 / Base / Whole; 2008–2025','status':'research_artifact','verification_status':status,'source_archives':expected_archives,'inputs':{name:sha256((results/name).read_bytes()).hexdigest() for name in inputs},'outputs':{name:sha256((docs/name).read_bytes()).hexdigest() for name in outputs},'raw_data_embedded':False,'generated_only':True,'remote_publication':'not_assessed'}
    (docs/'report-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return manifest



def render_pdf(markdown, output, executive=False, *, font_regular=None, font_bold=None, font_cjk=None, font_cjk_index=0):
    """Optional shareable PDFs; ReportLab is a rendering extra, not a core dependency."""
    import reportlab
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle
    # These optional macOS defaults are used only when present. Other systems
    # use standard PDF fonts unless the caller supplies portable TrueType files.
    regular = Path(font_regular) if font_regular else Path('/System/Library/Fonts/Supplemental/Arial.ttf')
    bold = Path(font_bold) if font_bold else Path('/System/Library/Fonts/Supplemental/Arial Bold.ttf')
    if (font_regular is None) != (font_bold is None):
        raise ValueError('Supply both --font-regular and --font-bold')
    if font_regular and (not regular.is_file() or not bold.is_file()):
        raise FileNotFoundError('The supplied regular and bold TrueType fonts must exist')
    font, heavy = 'Helvetica', 'Helvetica-Bold'
    if regular.exists() and bold.exists():
        pdfmetrics.registerFont(TTFont('ReportArial',str(regular)))
        pdfmetrics.registerFont(TTFont('ReportArialBold',str(bold)))
        font, heavy = 'ReportArial', 'ReportArialBold'
        pdfmetrics.registerFontFamily(font, normal=font, bold=heavy, italic=font, boldItalic=heavy)
    cjk_path = Path(font_cjk) if font_cjk else Path('/System/Library/Fonts/STHeiti Light.ttc')
    if font_cjk and not cjk_path.is_file():
        raise FileNotFoundError('The supplied CJK TrueType font must exist')
    if cjk_path.exists():
        pdfmetrics.registerFont(TTFont('ReportCJK',str(cjk_path),subfontIndex=font_cjk_index))
        chinese = 'ReportCJK'
    else:
        pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
        chinese = 'STSong-Light'
    ink=colors.HexColor('#173342'); muted=colors.HexColor('#536c77'); teal=colors.HexColor('#147d75')
    base=9.1 if executive else 10.0
    styles={
      'body':ParagraphStyle('body',fontName=font,fontSize=base,leading=base*1.45,textColor=ink,spaceAfter=7 if executive else 9),
      'title':ParagraphStyle('title',fontName=heavy,fontSize=20 if executive else 25,leading=24 if executive else 29,textColor=ink,spaceAfter=12),
      'h2':ParagraphStyle('h2',fontName=heavy,fontSize=14,leading=18,textColor=teal,spaceBefore=18,spaceAfter=8,keepWithNext=True),
      'cjk':ParagraphStyle('cjk',fontName=chinese,fontSize=10,leading=14,textColor=muted,spaceAfter=9),
      'cell':ParagraphStyle('cell',fontName=font,fontSize=8.0 if executive else 8.3,leading=11,textColor=ink),
      'head':ParagraphStyle('head',fontName=heavy,fontSize=7.5 if executive else 8.0,leading=10,textColor=ink),
    }
    def clean(value):
        value=re.sub(r'!\[([^\]]*)\]\(([^)]+)\)',r'\1',value)
        value=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',lambda m: '<link href="'+html.escape(m[2],quote=True)+'">'+html.escape(m[1])+'</link>' if m[2].startswith('https://') else html.escape(m[1]),value)
        value=re.sub(r'\*\*([^*]+)\*\*',r'<b>\1</b>',value)
        value=re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)',r'<i>\1</i>',value)
        value=re.sub(r'`([^`]+)`',r'\1',value)
        return value.replace('−','-').replace('–','-').replace('—','-')
    story=[];lines=markdown.splitlines();i=0;paragraph=[]
    def flush():
        if paragraph:
            text=' '.join(paragraph);style=styles['cjk'] if re.search('[\u4e00-\u9fff]',text) else styles['body']
            story.append(Paragraph(clean(text),style));paragraph.clear()
    while i<len(lines):
        line=lines[i]
        if line.startswith('<!--'):
            flush();i+=1;continue
        if line.startswith('!['):
            flush()
            match=re.match(r'!\[([^\]]*)\]\(([^)]+)\)',line)
            if match:
                image_path=ROOT/'docs'/match[2]
                if image_path.exists() and image_path.suffix=='.svg':
                    from xml.etree import ElementTree as ET
                    from reportlab.graphics.shapes import Drawing, Rect, String
                    svg=ET.fromstring(image_path.read_text());box=list(map(float,svg.attrib['viewBox'].split()));dw,dh=box[2:]
                    drawing=Drawing(dw,dh)
                    for item in svg.iter():
                        tag=item.tag.split('}')[-1];a=item.attrib
                        if tag=='rect':
                            drawing.add(Rect(float(a.get('x',0)),dh-float(a.get('y',0))-float(a['height']),float(a['width']),float(a['height']),fillColor=colors.HexColor(a.get('fill','#ffffff')),strokeColor=None,rx=float(a.get('rx',0))))
                        elif tag=='text':
                            drawing.add(String(float(a['x']),dh-float(a['y']),item.text or '',fontName=heavy if a.get('font-weight')=='600' else font,fontSize=float(a.get('font-size',14)),fillColor=colors.HexColor(a.get('fill','#173342'))))
                    scale=(A4[0]-88)/dw;drawing.scale(scale,scale);drawing.width=dw*scale;drawing.height=dh*scale
                    story.extend([drawing,Spacer(1,10)])
            i+=1;continue
        if line.startswith('|') and i+1<len(lines) and re.match(r'\|[\s:|\-]+\|$',lines[i+1]):
            flush();cells=lambda x:[c.strip() for c in x.strip().strip('|').split('|')]
            rows=[cells(line)];i+=2
            while i<len(lines) and lines[i].startswith('|'):
                rows.append(cells(lines[i]));i+=1
            count=len(rows[0]);width=A4[0]-88
            if count==6: proportions=[.09,.18,.13,.21,.16,.16]
            elif count==8:proportions=[.16,.11,.08,.07,.12,.12,.12,.22]
            elif count==3:proportions=[.15,.30,.55]
            elif count==4:proportions=[.33,.22,.22,.23]
            else:proportions=[1/count]*count
            total=sum(proportions);colwidths=[width*x/total for x in proportions]
            data=[[Paragraph(clean(c),styles['head' if n==0 else 'cell']) for c in row] for n,row in enumerate(rows)]
            grid=LongTable(data,colWidths=colwidths,repeatRows=1,hAlign='LEFT')
            grid.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eaf1f3')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f7fafb')]),('LINEBELOW',(0,0),(-1,-1),.35,colors.HexColor('#d6e0e4')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
            story.extend([grid,Spacer(1,10)]);continue
        if line.startswith('#'):
            flush();title=line.lstrip('#').strip();story.append(Paragraph(clean(title),styles['title' if line.startswith('# ') else 'h2']))
        elif line.startswith('- '):
            flush();story.append(Paragraph('• '+clean(line[2:]),styles['body']))
        elif not line.strip():flush()
        else:paragraph.append(line)
        i+=1
    flush()
    def footer(canvas,doc):
        canvas.saveState();canvas.setStrokeColor(colors.HexColor('#d6e0e4'));canvas.line(44,33,A4[0]-44,33)
        canvas.setFont(font,7.5);canvas.setFillColor(muted);canvas.drawString(44,22,'Historical research | v1.0.0');canvas.drawRightString(A4[0]-44,22,str(doc.page));canvas.restoreState()
    doc=SimpleDocTemplate(str(output),pagesize=A4,leftMargin=44,rightMargin=44,topMargin=36,bottomMargin=44,title=TITLE,author='Independent ETF research',pageCompression=1)
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return {'reportlab':reportlab.Version,'latin_font':font,'bold_font':heavy,'cjk_font':chinese,'font_inputs':{name:sha256(path.read_bytes()).hexdigest() for name,path in [('regular',regular),('bold',bold),('cjk',cjk_path)] if path.is_file()}}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',required=True,type=Path,help='formal historical Stage 9 output directory')
    parser.add_argument('--pdf',action='store_true',help='also render shareable PDFs; requires ReportLab')
    parser.add_argument('--font-regular',type=Path,help='optional regular TrueType font for portable PDF rendering')
    parser.add_argument('--font-bold',type=Path,help='optional bold TrueType font; provide with --font-regular')
    parser.add_argument('--font-cjk',type=Path,help='optional Chinese-capable TrueType font or TTC')
    parser.add_argument('--font-cjk-index',type=int,default=0,help='font index for a supplied TTC; default 0')
    arguments=parser.parse_args(argv)
    manifest=render(arguments.results.resolve(),ROOT/'docs')
    if arguments.pdf:
        for stem in ['research-report','executive-summary']:
            environment=render_pdf((ROOT/'docs'/(stem+'.md')).read_text(),ROOT/'docs'/(stem+'.pdf'),executive=stem=='executive-summary',font_regular=arguments.font_regular,font_bold=arguments.font_bold,font_cjk=arguments.font_cjk,font_cjk_index=arguments.font_cjk_index)
        manifest['pdf_environment']=environment
        manifest['pdfs']={name:sha256((ROOT/'docs'/name).read_bytes()).hexdigest() for name in ['research-report.pdf','executive-summary.pdf']}
        (ROOT/'docs/report-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Rendered verified English report, one-page summary, evidence manifest and SVG overview.')
    print('Verification:',manifest['verification_status'])
    return 0


if __name__=='__main__':
    raise SystemExit(main())
