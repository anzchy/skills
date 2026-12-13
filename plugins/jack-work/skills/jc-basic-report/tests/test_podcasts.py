import json
from html.parser import HTMLParser
from zipfile import ZipFile
from xml.etree import ElementTree as ET

import pytest
from conftest import SKILL, export_docx, run_build

SAMPLE = SKILL / 'tests/fixtures/sample-humanoid'


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.hrefs = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.hrefs.append(dict(attrs).get('href'))


def sample_rows():
    return json.loads((SAMPLE / 'podcasts.json').read_text())


def write_sample(tmp_path, rows=None, html=None):
    src = tmp_path / 'report.src.html'
    src.write_text(html if html is not None else (SAMPLE / src.name).read_text())
    (tmp_path / 'podcasts.json').write_text(json.dumps(sample_rows() if rows is None else rows))
    return src


@pytest.mark.parametrize('url', [None, 'https://podcasts.apple.com/us/podcast/example/id123?i=456&l=en'])
def test_episode_links_and_labels_survive_export(tmp_path, url):
    rows = sample_rows()
    if url:
        rows[0]['url'] = url
    out = tmp_path / 'report.html'
    result = run_build(write_sample(tmp_path, rows), out)
    assert not result.returncode, result.stderr
    html = out.read_text()
    with ZipFile(export_docx(out, tmp_path)) as doc:
        root = ET.fromstring(doc.read('word/document.xml'))
        text = ''.join(root.itertext())
        rels = ET.fromstring(doc.read('word/_rels/document.xml.rels'))
        targets = {r.get('Target') for r in rels if r.get('Type').endswith('/hyperlink')}
    for row in rows:
        label = '〔' + row['id'] + '〕'
        assert html.count(label) == text.count(label) >= 2
        assert row['note'] in text and row['title'] in text
        assert row['url'] in targets and row['url'] in Links(html).hrefs
    assert '节目摘要（未核原话）〔S5〕' in text
    assert '完整文字稿〔S4〕' in text


@pytest.mark.parametrize('field,value', [
    ('access', '链接失效'), ('identity', '嘉宾不符'), ('relevance', '内容不符'),
    ('medium', '二手转述'), ('url', 'https://example.com/search?q=test'),
    ('locator', ''), ('checked', '2026-02-31'), ('id', 'S5'),
    ('published', '2026-12-14'), ('medium', 'typo'),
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


@pytest.mark.parametrize('url', [
    'https://podcasts.apple.com/us/podcast/example/id123?i=456&l=en',
    'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
    'https://open.spotify.com/episode/1234567890abcdefghijkl',
    'https://www.xiaoyuzhoufm.com/episode/6aec1d68e93f6662833c3302',
])
def test_original_episode_url_formats_are_accepted_offline(tmp_path, url):
    rows = sample_rows()[:1]
    rows[0]['url'] = url
    html = '<p><!--PODCAST:S4--></p><ol class="sources"><!--PODCAST-SOURCES--></ol>'
    result = run_build(write_sample(tmp_path, rows, html), tmp_path / 'report.html')
    assert result.returncode == 0, result.stderr


def test_each_speaker_keeps_their_role_and_escapes_text(tmp_path):
    rows = sample_rows()
    rows[0]['speakers'] = [
        {'name': 'Host & A', 'role': 'Partner <pending>'},
        {'name': 'Guest B', 'role': 'CEO'},
    ]
    # Explicit pairs take precedence over stale legacy fields.
    rows[0].update(speaker='stale name', role='stale role')
    out = tmp_path / 'report.html'
    result = run_build(write_sample(tmp_path, rows), out)
    assert result.returncode == 0, result.stderr
    html = out.read_text()
    assert 'Host &amp; A（Partner &lt;pending&gt;）；Guest B（CEO）。' in html
    assert 'stale name' not in html
    with ZipFile(export_docx(out, tmp_path)) as doc:
        text = ''.join(ET.fromstring(doc.read('word/document.xml')).itertext())
    assert 'Host & A（Partner <pending>）；Guest B（CEO）。' in text
    assert '夏志进（祥峰投资管理合伙人）' in text  # Original schema remains readable.


@pytest.mark.parametrize('people', [None, [], {}, ['name'], [{'name': 'A'}],
                                    [{'name': 'A', 'role': ' '}],
                                    [{'name': 'A', 'role': 3}]])
def test_malformed_speakers_do_not_fall_back_to_legacy_fields(tmp_path, people):
    rows = sample_rows()
    rows[0].update(speakers=people, speaker='legacy', role='legacy')
    result = run_build(write_sample(tmp_path, rows), tmp_path / 'report.html')
    assert result.returncode == 1 and 'speakers' in result.stderr


def test_repeated_reference_only_repeats_the_source_number(tmp_path):
    rows = sample_rows()
    html = (SAMPLE / 'report.src.html').read_text().replace(
        '<!--PODCAST:S4-->', '<!--PODCAST:S4--> 再次引用 <!--PODCAST:S4-->')
    out = tmp_path / 'report.html'
    result = run_build(write_sample(tmp_path, rows, html), out)
    assert result.returncode == 0, result.stderr
    text = out.read_text()
    assert text.count(rows[0]['note']) == 1
    assert '再次引用 〔S4〕' in text
    assert text.count('<li id="S4">') == 1


@pytest.mark.parametrize('payload,error', [
    ({}, '应为数组'), ([], '缺少播客记录'),
])
def test_missing_records_or_non_array_payload(tmp_path, payload, error):
    result = run_build(write_sample(tmp_path, payload), tmp_path / 'report.html')
    assert result.returncode == 1 and error in result.stderr


def test_markers_require_the_episode_file_even_in_draft(tmp_path):
    src = write_sample(tmp_path)
    (tmp_path / 'podcasts.json').unlink()
    result = run_build(src, tmp_path / 'report.html', '--draft')
    assert result.returncode == 1 and '播客来源检查失败' in result.stderr
    assert 'podcasts.json' in result.stderr


def test_episode_reference_after_the_source_marker_is_rejected(tmp_path):
    html = (SAMPLE / 'report.src.html').read_text().replace(
        '<!--PODCAST-SOURCES-->', '<!--PODCAST-SOURCES--><!--PODCAST:S4-->')
    result = run_build(write_sample(tmp_path, html=html), tmp_path / 'report.html')
    assert result.returncode == 1 and '播客引用应在正文' in result.stderr


def test_duplicate_episode_url_is_rejected(tmp_path):
    rows = sample_rows()
    rows[1]['url'] = rows[0]['url']
    result = run_build(write_sample(tmp_path, rows), tmp_path / 'report.html')
    assert result.returncode == 1 and '单集重复' in result.stderr


def test_uncited_episode_record_is_rejected(tmp_path):
    rows = sample_rows()
    rows.append(dict(rows[0], id='S8'))
    result = run_build(write_sample(tmp_path, rows), tmp_path / 'report.html')
    assert result.returncode == 1 and '播客编号未被正文引用' in result.stderr


@pytest.mark.parametrize('payload', ['{invalid json', '{"unrelated": true}'])
def test_older_report_ignores_unrelated_episode_file(tmp_path, payload):
    html = '<html><body><p>原有正文〔S1〕。</p><ol class="sources"><li id="S1">旧来源</li></ol></body></html>'
    src = write_sample(tmp_path, html=html)
    (tmp_path / 'podcasts.json').write_text(payload)
    out = tmp_path / 'report.html'
    result = run_build(src, out)
    assert result.returncode == 0, result.stderr
    assert out.read_text() == html


@pytest.mark.parametrize('evidence_state', ['valid', 'missing', 'invalid'])
def test_podcast_and_appendix_c_gates_coexist(tmp_path, evidence_state):
    from test_build_evidence import PAGE, appendix_c, write_evidence
    # Keep appendix C's S9 independent from podcast S4/S5 in the same sources list.
    body = ('<p><!--PODCAST:S4--></p><p><!--PODCAST:S5--></p>' + appendix_c()).replace(
        '</ol>', '<!--PODCAST-SOURCES--></ol>')
    src = write_sample(tmp_path, html=PAGE.format(body=body))
    if evidence_state == 'valid':
        write_evidence(tmp_path)
    elif evidence_state == 'invalid':
        write_evidence(tmp_path, content='pending')
    out = tmp_path / 'report.html'
    result = run_build(src, out)
    if evidence_state == 'valid':
        assert result.returncode == 0, result.stderr
        assert all(f'id="{sid}"' in out.read_text() for sid in ('S4', 'S5', 'S9'))
    else:
        assert result.returncode == 1 and '附录 C 证据清单检查失败' in result.stderr
