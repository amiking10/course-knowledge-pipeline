"""End-to-end CLI test, using an invented PDF and diagnostic text parser only."""
import json
import os
import shutil
import subprocess
import sys

import pymupdf


def test_generated_pdf_cli_export_and_negative_gate(tmp_path):
    source = tmp_path / 'SyntheticCourse'
    source.mkdir()
    with pymupdf.open() as doc:
        for text in ['Synthetic signal example: a sinusoid repeats periodically.',
                     'Synthetic receiver example: the observation contains noise.']:
            doc.new_page().insert_text((50, 80), text)
        doc.save(source / 'lecture.pdf')
    output = tmp_path / 'course'
    upload, internal = output / 'UPLOAD_TO_CHATGPT', output / 'INTERNAL'
    internal.mkdir(parents=True)
    db = internal / 'course.sqlite3'

    def cli(*args, expected=0):
        result = subprocess.run([sys.executable, '-m', 'course_pipeline.cli', '--db', str(db),
                                 *map(str, args)], capture_output=True, text=True,
                                encoding='utf-8', errors='replace',
                                env={**os.environ, 'PYTHONUTF8': '1'})
        assert result.returncode == expected, result.stdout + result.stderr
        return result.stdout

    cli('scan', source)
    cli('parse', source, '--backend', 'pymupdf-diagnostic')
    cli('export', upload)
    cli('export-pdf', source, upload / 'course_original_visuals.pdf')
    cli('build-knowledge', internal)
    cli('build-index', internal)
    for filename in ('COURSE_INDEX.md', 'COURSE_KNOWLEDGE.md'):
        shutil.copyfile(internal / filename, upload / filename)
    cli('project-instructions', source.name, internal / 'PROJECT_INSTRUCTIONS.md')
    cli('quality-report', internal)
    args = ('verify-export', upload, '--source-dir', source, '--quality-report',
            internal / 'QUALITY_REPORT.json', '--require-visuals', '--strict-indexes')
    report = json.loads(cli(*args))
    assert report['passed'] and report['sources'] == 1 and report['bundles'] == 1
    assert report['status'] == 'package_integrity_only_not_content_accuracy'
    manifest = json.loads((upload / 'manifest.json').read_text(encoding='utf-8'))
    assert len(manifest) == 1 and manifest[0]['pages'] == 2
    assert manifest[0]['backend'] == 'pymupdf-diagnostic'
    assert 'Synthetic signal example' in (upload / 'course_sources_001.md').read_text(encoding='utf-8')
    assert 'Synthetic receiver example' in (upload / 'course_sources_001.md').read_text(encoding='utf-8')
    with pymupdf.open(upload / 'course_original_visuals.pdf') as pdf:
        assert pdf.page_count == 2
    assert (internal / 'PROJECT_INSTRUCTIONS.md').is_file()
    assert not (upload / 'PROJECT_INSTRUCTIONS.md').exists()
    assert not (upload / 'course.sqlite3').exists()
    # A deliberately unsafe artifact must make the actual CLI return a failing exit code.
    (upload / 'private.db').write_text('synthetic private file', encoding='utf-8')
    rejected = json.loads(cli(*args, expected=3))
    assert not rejected['passed'] and any('private.db' in error for error in rejected['errors'])
