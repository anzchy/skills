import json
from zipfile import ZipFile
from xml.etree import ElementTree as ET

import pytest
from conftest import SKILL, export_docx, run_build

SAMPLE = SKILL / 'tests/fixtures/sample-humanoid'


def test_episode_links_and_labels_survive_export(tmp_path):
    out = tmp_path / 'report.html'
    result = run_build(SAMPLE / 'report.src.html', out)
    assert not result.returncode, result.stderr
    html = out.read_text()
    with ZipFile(export_docx(out, tmp_path)) as doc:
        root = ET.fromstring(doc.read('word/document.xml'))
        text = ''.join(root.itertext())
        rels = ET.fromstring(doc.read('word/_rels/document.xml.rels'))
        targets = {r.get('Target') for r in rels if r.get('Type').endswith('/hyperlink')}
    for row in json.loads((SAMPLE / 'podcasts.json').read_text()):
        label = '〔' + row['id'] + '〕'
        assert html.count(label) == text.count(label) >= 2
        assert row['note'] in text and row['title'] in text
        assert row['url'] in targets and row['url'] in html
    assert '节目摘要（未核原话）〔S5〕' in text
    assert '完整文字稿〔S4〕' in text


@pytest.mark.parametrize('field,value', [
    ('access', '链接失效'), ('identity', '嘉宾不符'), ('relevance', '内容不符'),
    ('medium', '二手转述'), ('url', 'https://example.com/search?q=test'),
    ('locator', ''), ('checked', '2026-02-31'), ('id', 'S5'),
])
def test_reject_unusable_episode(tmp_path, field, value):
    rows = json.loads((SAMPLE / 'podcasts.json').read_text())
    rows[0][field] = value
    (tmp_path / 'podcasts.json').write_text(json.dumps(rows))
    src = tmp_path / 'report.src.html'
    src.write_text((SAMPLE / src.name).read_text())
    result = run_build(src, tmp_path / 'report.html')
    assert result.returncode == 1 and '播客来源检查失败' in result.stderr


@pytest.mark.parametrize('old,new', [
    ('<!--PODCAST:S4-->', '<!--PODCAST:S9-->'),
    ('<!--PODCAST-SOURCES-->', ''),
    ('id="S1"', 'id="S4"'),
    ('class="sources"', 'class="other"'),
])
def test_reject_broken_reference(tmp_path, old, new):
    src = tmp_path / 'report.src.html'
    src.write_text((SAMPLE / src.name).read_text().replace(old, new))
    (tmp_path / 'podcasts.json').write_bytes((SAMPLE / 'podcasts.json').read_bytes())
    result = run_build(src, tmp_path / 'report.html')
    assert result.returncode == 1 and '播客来源检查失败' in result.stderr


def test_episode_in_paginated_report(context, tmp_path):
    from test_pagination import open_report
    out = tmp_path / 'report.html'
    result = run_build(SAMPLE / 'report.src.html', out)
    assert result.returncode == 0, result.stderr
    page = open_report(context, out)
    assert page.locator('.sheet ol.sources a').count() == 2
    assert '节目摘要（未核原话）〔S5〕' in page.locator('#report').inner_text()
    page.close()
