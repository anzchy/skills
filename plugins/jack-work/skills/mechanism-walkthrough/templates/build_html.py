#!/usr/bin/env python3
"""Markdown → one self-contained HTML page (no external dependency).

Usage:   python3 -I build_html.py <input.md> <output.html>

The three fig*() functions below draw the figures of the example in
lpu-gpgpu-prefill-decode.md and are matched to its ```mermaid blocks in order.
For a new document, rewrite them (box() and Seq are reusable helpers).
"""
import html, re, sys

MD, OUT = sys.argv[1], sys.argv[2]
src = open(MD, encoding='utf8').read()

CSS = """
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;color:#1e293b;background:#f8fafc;line-height:1.75}
.wrap{display:flex;max-width:1240px;margin:0 auto}
nav{position:sticky;top:0;align-self:flex-start;width:250px;height:100vh;overflow:auto;padding:28px 16px;border-right:1px solid #e2e8f0;font-size:13px}
nav a{display:block;color:#475569;text-decoration:none;padding:4px 6px;border-radius:6px}nav a:hover,nav a.on{background:#e2e8f0}nav a.l3{padding-left:18px;font-size:12.5px}
nav .t{font-weight:700;margin-bottom:10px;color:#0f172a}
main{flex:1;min-width:0;padding:36px 48px 80px;background:#fff}
h1{font-size:28px;line-height:1.35;margin:0 0 18px}h2{font-size:22px;margin-top:44px;padding-bottom:6px;border-bottom:2px solid #e2e8f0}h3{font-size:17px;margin-top:30px}
blockquote{margin:0 0 20px;padding:12px 16px;background:#f1f5f9;border-left:4px solid #6366f1;border-radius:6px;font-size:14px;color:#334155}
blockquote p{margin:6px 0}
.tw{overflow-x:auto;margin:14px 0}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border:1px solid #e2e8f0;padding:8px 10px;vertical-align:top;text-align:left}th{background:#f1f5f9}
tr:nth-child(even) td{background:#fafafa}
figure{margin:20px 0;padding:14px;border:1px solid #e2e8f0;border-radius:12px;background:#fff}figure svg{width:100%;height:auto;font-family:inherit}
figcaption{text-align:center;font-size:13px;color:#64748b;margin-top:6px}
code{background:#f1f5f9;padding:1px 5px;border-radius:4px;font-size:.9em}a{color:#4f46e5;word-break:break-all}
hr{border:none;border-top:1px dashed #cbd5e1;margin:48px 0 0}
ul.sum{background:#eef2ff;border-radius:10px;padding:14px 14px 14px 34px}
li{margin:4px 0}
@media (max-width:900px){nav{display:none}main{padding:22px}}
@media print{nav{display:none}}
"""

# ---------------- SVG 助手 ----------------
FONT = 'font-family="-apple-system,PingFang SC,Hiragino Sans GB,Microsoft YaHei,sans-serif"'
def esc(s): return html.escape(s, quote=False)
def lines(txt, x, y, size=13, anchor='middle', fill='#1e293b', weight=400, lh=17):
    out = []
    for i, l in enumerate(txt.split('\n')):
        out.append(f'<text x="{x}" y="{y + i*lh}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}" fill="{fill}" {FONT}>{esc(l)}</text>')
    return ''.join(out)
def marker(i, color='#475569'):
    return f'<marker id="ar{i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker>'
STY = {'user': ('#f1f5f9', '#64748b'), 'sched': ('#eef2ff', '#6366f1'), 'gpu': ('#ecfdf5', '#10b981'), 'lpu': ('#fff7ed', '#f97316')}

def box(x, y, w, h, title, sub, kind):
    f, s = STY[kind]
    g = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{f}" stroke="{s}" stroke-width="1.6"/>'
    g += lines(title, x + w/2, y + 28 if not sub else y + h/2 - 4, 14, weight=700)
    if sub: g += lines(sub, x + w/2, y + h/2 + 16, 12)
    return g

def fig1():
    g = f'<defs>{marker(1)}</defs>'
    g += box(10, 40, 160, 76, '用户提问', '几千个字', 'user')
    g += box(215, 40, 190, 76, 'GPU 预填充', '一次算完整段', 'gpu')
    g += box(520, 40, 170, 76, 'LPU 解码', '逐字生成', 'lpu')
    g += box(735, 40, 155, 76, '答案流式输出', '', 'user')
    g += '<line x1="172" y1="78" x2="213" y2="78" stroke="#475569" stroke-width="1.6" marker-end="url(#ar1)"/>'
    g += '<line x1="407" y1="78" x2="518" y2="78" stroke="#475569" stroke-width="1.6" marker-end="url(#ar1)"/>'
    g += '<line x1="692" y1="78" x2="733" y2="78" stroke="#475569" stroke-width="1.6" marker-end="url(#ar1)"/>'
    g += lines('读题笔记 KV 缓存', 462, 68, 12, fill='#334155')
    g += box(300, 168, 300, 60, '调度软件', '如 Nvidia Dynamo', 'sched')
    g += '<line x1="380" y1="166" x2="330" y2="118" stroke="#6366f1" stroke-width="1.4" stroke-dasharray="5 4" marker-end="url(#ar1)"/>'
    g += '<line x1="520" y1="166" x2="600" y2="118" stroke="#6366f1" stroke-width="1.4" stroke-dasharray="5 4" marker-end="url(#ar1)"/>'
    g += lines('分派请求', 330, 150, 12, fill='#6366f1') + lines('分派请求', 610, 150, 12, fill='#6366f1')
    return ('<svg viewBox="0 0 900 250" role="img" aria-label="一页读懂：GPU 读题，LPU 作答">' + g + '</svg>', '图 1　主干：GPU 读题，LPU 作答')

class Seq:
    def __init__(self, lifes, top=62, gap=40):
        self.lifes = lifes  # list of (key,label,x,kind)
        self.x = {k: x for k, _, x, _ in lifes}
        self.y = top + 36; self.gap = gap; self.body = []; self.frames = []; self.stack = []
    def msg(self, a, b, label, dashed=False, lh=1):
        y = self.y + 6; xa, xb = self.x[a], self.x[b]
        d = ' stroke-dasharray="6 4"' if dashed else ''
        d1 = 8 if xb > xa else -8
        self.body.append(f'<line x1="{xa + (4 if xb>xa else -4)}" y1="{y}" x2="{xb - (0 if True else 0)}" y2="{y}" stroke="#475569" stroke-width="1.5"{d} marker-end="url(#ar2)"/>')
        self.body.append(lines(label, (xa + xb)/2, y - 7 - (lh-1)*17, 12.5, fill='#1e293b'))
        self.y += self.gap + (lh-1)*17
    def own(self, a, label, side='R', lh=1, w=170):
        x = self.x[a]; y = self.y
        self.body.append(f'<rect x="{x-5}" y="{y-8}" width="10" height="{22 + (lh-1)*17}" rx="2" fill="#e2e8f0" stroke="#94a3b8"/>')
        if side == 'R': self.body.append(lines(label, x + 14, y + 4, 12.5, 'start'))
        else: self.body.append(lines(label, x - 14, y + 4, 12.5, 'end'))
        self.y += self.gap + (lh-1)*17 - 4
    def note(self, a, label):
        x = self.x[a]; y = self.y
        self.body.append(f'<rect x="{x-200}" y="{y-12}" width="400" height="28" rx="6" fill="#fef9c3" stroke="#eab308"/>')
        self.body.append(lines(label, x, y + 7, 12.5, fill='#713f12'))
        self.y += self.gap - 2
    def loop_start(self, label):
        self.y += 8
        self.stack.append((self.y - 20, label)); self.y += 22
    def loop_end(self):
        y0, label = self.stack.pop(); depth = len(self.stack)
        x0 = 12 + depth * 14; x1 = 888 - depth * 14
        self.frames.append(f'<rect x="{x0}" y="{y0}" width="{x1-x0}" height="{self.y - y0 + 2}" rx="8" fill="none" stroke="#94a3b8" stroke-dasharray="5 4"/>')
        self.frames.append(f'<rect x="{x0}" y="{y0}" width="{14*len(label)+22}" height="20" rx="6" fill="#e2e8f0"/>')
        self.frames.append(lines(label, x0 + 8, y0 + 14, 12, 'start', '#334155', 700))
        self.y += 26
    def svg(self, label):
        H = self.y + 20
        g = f'<defs>{marker(2)}</defs>'
        for k, name, x, kind in self.lifes:
            f, s = STY[kind]
            g += f'<line x1="{x}" y1="52" x2="{x}" y2="{H - 14}" stroke="#cbd5e1" stroke-width="1.5"/>'
            bw = max(156, int(len(name)*13.8 + 34))
            g += f'<rect x="{x-bw/2}" y="14" width="{bw}" height="38" rx="8" fill="{f}" stroke="{s}" stroke-width="1.6"/>'
            g += lines(name, x, 38, 13.5, weight=700)
        g += ''.join(self.frames) + ''.join(self.body)
        return f'<svg viewBox="0 0 900 {H}" role="img" aria-label="{esc(label)}">' + g + '</svg>'

def fig2():
    s = Seq([('u', '用户', 100, 'user'), ('s', '调度软件', 330, 'sched'), ('g', 'GPU（H200 或 Rubin）', 560, 'gpu'), ('l', 'LPU 集群', 790, 'lpu')])
    s.msg('u', 's', '提交 8,000 token 的提问')
    s.msg('s', 'g', '分派预填充')
    s.own('g', '整段并行计算：\n生成 KV 缓存和第一个字', 'R', lh=2)
    s.y += 14
    s.msg('g', 'u', '第一个字（预填充直接产出）', dashed=True)
    s.msg('g', 'l', '交接 KV 缓存（每轮对话一次）')
    s.loop_start('之后每生成一个字')
    s.own('l', '参数在片上 SRAM 流过，\n生成下一个字', 'L', lh=2)
    s.y += 14
    s.msg('l', 'u', '流式输出', dashed=True)
    s.loop_end()
    s.msg('l', 's', '答完，释放资源', dashed=True)
    return (s.svg('一个请求的走法'), '图 2　一个请求从进来到答完（第一个字由预填充直接产出）')

def fig3():
    s = Seq([('g', 'GPU 机柜（注意力 + KV 缓存）', 230, 'gpu'), ('l', 'LPU 机柜（前馈网络参数常驻 SRAM）', 670, 'lpu')], gap=38)
    s.note('g', '预填充：整段并行，生成 KV 缓存')
    s.loop_start('每生成 1 个字')
    s.loop_start('每一层')
    s.own('g', '读本层 KV 缓存，算注意力', 'R')
    s.msg('g', 'l', '送出中间结果（约 16 KB）')
    s.own('l', '用 SRAM 里的前馈参数计算', 'L')
    s.msg('l', 'g', '送回本层结果', dashed=True)
    s.loop_end()
    s.own('g', '得到新字，把它的 K、V 追加进缓存', 'R')
    s.loop_end()
    return (s.svg('注意力与前馈分离的往返'), '图 3　注意力/前馈分离：每个 token 的每一层都要来回一次')

FIGS = [fig1, fig2, fig3]

# ---------------- Markdown → HTML ----------------
def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)', r'<a href="\2">\1</a>', s)
    return s

def slug(i): return f's{i}'

def convert(md):
    L = md.split('\n'); i = 0; out = []; nav = []; fig_n = 0; hid = 0; after_h2_summary = False
    def para_flush(buf):
        if buf: out.append('<p>' + inline(' '.join(buf)) + '</p>')
    buf = []
    while i < len(L):
        ln = L[i]
        if ln.startswith('```mermaid'):
            para_flush(buf); buf = []
            i += 1
            while not L[i].startswith('```'):
                i += 1
            svg, cap = FIGS[fig_n](); fig_n += 1
            out.append(f'<figure>{svg}<figcaption>{esc(cap)}</figcaption></figure>'); i += 1; continue
        if re.match(r'^#{1,3} ', ln):
            para_flush(buf); buf = []
            lvl = len(ln) - len(ln.lstrip('#')); text = ln[lvl:].strip(); hid += 1
            if lvl == 1: out.append(f'<h1>{inline(text)}</h1>')
            else:
                out.append(f'<h{lvl} id="{slug(hid)}">{inline(text)}</h{lvl}>')
                nav.append((lvl, slug(hid), re.sub(r'[*`]', '', text)))
            after_h2_summary = (lvl == 2 and '一页读懂' in text)
            i += 1; continue
        if ln.strip() == '---':
            para_flush(buf); buf = []; out.append('<hr>'); i += 1; continue
        if ln.startswith('>'):
            para_flush(buf); buf = []; paras = []; cur = []
            while i < len(L) and L[i].startswith('>'):
                c = L[i][1:].strip()
                if c == '':
                    if cur: paras.append(' '.join(cur)); cur = []
                else: cur.append(c)
                i += 1
            if cur: paras.append(' '.join(cur))
            out.append('<blockquote>' + ''.join(f'<p>{inline(p)}</p>' for p in paras) + '</blockquote>'); continue
        if ln.startswith('|'):
            para_flush(buf); buf = []; rows = []
            while i < len(L) and L[i].startswith('|'):
                rows.append([c.strip() for c in L[i].strip().strip('|').split('|')]); i += 1
            head, body = rows[0], rows[2:]
            t = '<div class="tw"><table><thead><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in head) + '</tr></thead><tbody>'
            for r in body: t += '<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>'
            out.append(t + '</tbody></table></div>'); continue
        m_ul = re.match(r'^- (.*)', ln); m_ol = re.match(r'^(\d+)\. (.*)', ln)
        if m_ul or m_ol:
            para_flush(buf); buf = []; tag = 'ul' if m_ul else 'ol'; items = []
            pat = r'^- (.*)' if m_ul else r'^\d+\. (.*)'
            while i < len(L) and re.match(pat, L[i]):
                items.append(re.match(pat, L[i]).group(1)); i += 1
            cls = ' class="sum"' if (after_h2_summary and tag == 'ul') else ''
            out.append(f'<{tag}{cls}>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + f'</{tag}>')
            after_h2_summary = False; continue
        if ln.strip() == '':
            para_flush(buf); buf = []; i += 1; continue
        buf.append(ln.strip()); i += 1
    para_flush(buf)
    return '\n'.join(out), nav, fig_n

body, nav, nfig = convert(src)
title = re.search(r'^# (.*)', src, re.M).group(1)
nav_html = '<div class="t">目录</div>' + ''.join(f'<a class="{"l3" if l == 3 else ""}" href="#{i}">{esc(t)}</a>' for l, i, t in nav)
SCRIPT = """
(function(){var links=[].slice.call(document.querySelectorAll('nav a')),hs=links.map(function(a){return document.getElementById(a.getAttribute('href').slice(1))});
function on(){var y=window.scrollY+120,k=0;for(var i=0;i<hs.length;i++){if(hs[i]&&hs[i].offsetTop<=y)k=i}links.forEach(function(a,i){a.classList.toggle('on',i===k)})}
window.addEventListener('scroll',on,{passive:true});on()})();
"""
page = f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title><style>{CSS}</style></head><body><div class="wrap"><nav>{nav_html}</nav><main>{body}</main></div><script>{SCRIPT}</script></body></html>'
open(OUT, 'w', encoding='utf8').write(page)
print('figs', nfig, 'nav', len(nav), 'bytes', len(page))
