"""Optional offline HTML exports using the installed mistune 3.4.0 renderer."""
from pathlib import Path
import mistune

root=Path(__file__).resolve().parent
render=mistune.create_markdown(escape=False,plugins=['table'])
style="""
@page {size:A4;margin:18mm}
body{max-width:76rem;margin:2rem auto;padding:0 1rem;color:#271e38;font:16px/1.55 system-ui,sans-serif}
h1,h2,h3{line-height:1.2}h2{margin-top:2rem}table{border-collapse:collapse;font-size:.92rem}
td,th{padding:.4rem;text-align:left;vertical-align:top;border-bottom:1px solid #bbb}
pre,code{white-space:pre-wrap;overflow-wrap:anywhere}pre{padding:1rem;background:#f1f0f4}
section.memo{max-width:52rem}article{overflow-x:auto}
@media print{body{margin:0;padding:0;font:10pt/1.4 sans-serif}section.memo{break-before:page;break-after:page}
h1,h2,h3{break-after:avoid}tr{break-inside:avoid}article{overflow:visible}td,th{padding:2pt}table{font-size:8pt}}
"""
memo=(root/'memo.md').read_text(encoding='utf-8-sig').strip()
for name in ('memo','report'):
    source=(root/(name+'.md')).read_text(encoding='utf-8-sig').strip()
    before,after=source.split(memo,1)
    html=render(before)+'<section class="memo">'+render(memo)+'</section>'+render(after)
    page='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Zippto Night Owl '+name+'</title><style>'+style+'</style></head><body><article>'+html+'</article></body></html>'
    (root/(name+'.html')).write_text(page,encoding='utf8')
