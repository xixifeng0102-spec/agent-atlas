"""导出网页所需知识库；使用现有大纲解析器，不建立第二份课程目录。"""
import json
import posixpath
import re
from pathlib import Path
from knowledge_graph import ROOT, read_current

REFERENCE_SOURCES = {
    'outline.md': 'content/reference/outline.md',
    'docs/unlock-rules.md': 'content/reference/unlock-rules.md',
}
INTERNAL_LINK = re.compile(r'(?<!!)\[([^\]]*)\]\((?!#|https?://|mailto:)([^)\s]+)\)')

def publish_links(source: str, origin: str, documents: dict) -> str:
    """把相对链接改写为导出后的公开路径；未导出的内部记录只保留标题文字。"""
    result, position = [], 0
    for match in INTERNAL_LINK.finditer(source):
        label, target = match.group(1), match.group(2)
        path, _, anchor = target.partition('#')
        resolved = posixpath.normpath(
            posixpath.join(posixpath.dirname(origin), path)
        )
        exported = REFERENCE_SOURCES.get(resolved, resolved)
        before = source[position:match.start()]
        if exported not in documents:
            cjk = r'[\u4e00-\u9fff]'
            if re.search(rf'{cjk} $', before) and re.match(cjk, label):
                before = before[:-1]
            result.append(before + label)
        else:
            suffix = f'#{anchor}' if anchor else ''
            result.append(before + f'[{label}](/{exported}{suffix})')
        position = match.end()
    result.append(source[position:])
    return ''.join(result)

def export_catalog():
    graph = read_current(ROOT)
    source = (ROOT / 'outline.md').read_text()
    labels = dict(re.findall(r'([CB]\d+)\["([^"\n]+)"\]', source))
    documents = {}
    for node in graph['nodes']:
        alias = 'C' + node['number'] if node['kind'] == 'core' else node['number']
        node['label'] = re.sub(r'^[A-Z]?\d+\s*', '', labels[alias]).replace(' · 样稿', '')
        for name in node.pop('files'):
            documents[name] = (ROOT / name).read_text()
    references = {
        f'content/reference/{name}.md': source_path
        for name, source_path in (
            ('outline', ROOT / 'outline.md'),
            ('unlock-rules', ROOT / 'docs/unlock-rules.md'),
        )
        if source_path.exists()
    }
    documents.update(dict.fromkeys(references, ''))
    for path, source_path in references.items():
        documents[path] = publish_links(
            source_path.read_text(), source_path.relative_to(ROOT).as_posix(), documents
        )
    bonus_file = ROOT / 'docs/bonus-reading.md'
    if bonus_file.exists():
        parts = re.split(r'(?m)^## (B\d+ · .+)\n', bonus_file.read_text())
        for title, body in zip(parts[1::2], parts[2::2]):
            number = title.split(' · ', 1)[0].lower()
            documents[f'content/bonus/{number}.md'] = publish_links(
                f'# {title}\n\n' + body.strip() + '\n',
                'docs/bonus-reading.md',
                documents,
            )
    return {'nodes': graph['nodes'], 'edges': graph['edges'], 'documents': documents}

def write_catalog(target: Path, data: dict) -> bool:
    encoded = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    if target.exists() and target.read_bytes() == encoded:
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encoded)
    return True

def write_web_catalog(target: Path, data: dict) -> bool:
    documents = data['documents']
    catalog = {
        'nodes': data['nodes'],
        'edges': data['edges'],
        'documentPaths': sorted(path for path, source in documents.items() if source),
    }
    lessons = target.parent / 'lessons'
    by_chapter = {}
    for path, source in documents.items():
        chapter_id = path.split('/', 2)[1]
        by_chapter.setdefault(chapter_id, {})[path] = source

    changed = False
    for chapter_id, chapter_documents in by_chapter.items():
        changed |= write_catalog(lessons / f'{chapter_id}.json', chapter_documents)
    for old in lessons.glob('*.json'):
        if old.stem not in by_chapter:
            old.unlink()
            changed = True
    return write_catalog(target, catalog) or changed

if __name__ == '__main__':
    changed = write_web_catalog(ROOT / 'src/generated/catalog.json', export_catalog())
    print('已同步网页目录和分章教材' if changed else '知识库内容未变化')
