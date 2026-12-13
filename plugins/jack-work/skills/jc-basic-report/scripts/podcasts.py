"""Render manually reviewed episode notes. No fetching or semantic verification."""
from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from verify_resources import banned_url, sensitive_param, valid_date, parse_report

MARK = re.compile(r'<!--PODCAST:(S[1-9][0-9]*)-->')
LIST = '<!--PODCAST-SOURCES-->'
FIELDS = ('id url title show published checked interest medium locator '
          'note access identity relevance').split()


def speaker_label(row):
    """Prefer explicit person/role pairs; accept the original single-speaker schema."""
    if 'speakers' in row:
        people = row['speakers']
    else:
        people = [{'name': row.get('speaker'), 'role': row.get('role')}]
    if not isinstance(people, list) or not people or any(
        not isinstance(person, dict) or any(
            not isinstance(person.get(key), str) or not person[key].strip()
            for key in ('name', 'role')
        ) for person in people
    ):
        raise ValueError('播客 speakers 须为非空数组，每人须有非空 name 和 role（旧记录可用 speaker/role）')
    return '；'.join(f"{escape(person['name'])}（{escape(person['role'])}）" for person in people)


def episode(row):
    if not isinstance(row, dict) or any(
        not isinstance(row.get(k), str) or not row[k].strip() for k in FIELDS
    ):
        raise ValueError('播客字段缺失或为空，请核对样例')
    speakers = speaker_label(row)
    sid, url = row['id'], row['url']
    p = urlsplit(url)
    if (p.scheme != 'https' or not p.hostname or p.username is not None
            or not p.path.strip('/') or re.search(r'\s', url)
            or banned_url(url) or sensitive_param(url)):
        raise ValueError(f'{sid} 需要单集直链')
    if (row['access'], row['identity'], row['relevance']) != ('可访问', '匹配', '匹配'):
        raise ValueError(f'{sid} 链接、发言人或内容未通过人工核验')
    if not valid_date(row['checked']) or (row['published'] != '待核' and (
            not valid_date(row['published']) or row['published'] > row['checked'])):
        raise ValueError(f'{sid} 发布或核验日期错误')
    if row['medium'] not in ('原音频', '完整文字稿', '节目摘要'):
        raise ValueError(f'{sid} medium 须为 原音频/完整文字稿/节目摘要；二手转述仅供检索')
    e = {key: escape(row[key]) for key in FIELDS}
    label = '节目摘要（未核原话）' if e['medium'] == '节目摘要' else e['medium']
    note = f"{label}〔{sid}〕{e['note']}"
    source = (f'<li id="{sid}">〔{sid}〕{e["show"]} · <a href="{e["url"]}">{e["title"]}</a>'
              f"。{speakers}。发布 {e['published']}，核验 {e['checked']}。"
              f"{label}，{e['locator']}。投资关系 {e['interest']}。</li>")
    return note, source


def render_podcasts(base: Path, html: str) -> str:
    if '<!--PODCAST' not in html:
        return html
    refs = set(MARK.findall(html))
    if not refs or html.count(LIST) != 1 or '<!--PODCAST' in MARK.sub('', html.replace(LIST, '')):
        raise ValueError('正文需有播客引用，附录 B 需有且仅有一个播客来源标记')
    before, after = html.split(LIST)
    if set(MARK.findall(before)) != refs or MARK.search(after):
        raise ValueError('播客引用应在正文')
    rows = json.loads((base / 'podcasts.json').read_text(encoding='utf-8'))
    if not isinstance(rows, list):
        raise ValueError('podcasts.json 应为数组')
    notes, sources, urls = {}, [], set()
    existing = parse_report(html).sources
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str) or row['id'] not in refs:
            raise ValueError('播客编号未被正文引用')
        sid = row['id']
        note, source = episode(row)
        if sid in existing or sid in notes or row['url'] in urls:
            raise ValueError(f'{sid} 来源编号或单集重复')
        notes[sid] = note
        sources.append(source)
        urls.add(row['url'])
    if refs != notes.keys():
        raise ValueError(f'缺少播客记录 {sorted(refs - notes.keys())}')
    seen = set()

    def cite(match):
        sid = match[1]
        if sid in seen:
            return f'〔{sid}〕'
        seen.add(sid)
        return notes[sid]

    result = MARK.sub(cite, html).replace(LIST, '\n'.join(sources))
    if not refs.issubset(parse_report(result).sources):
        raise ValueError('播客来源标记应放在附录 B 的 ol.sources 中')
    return result
