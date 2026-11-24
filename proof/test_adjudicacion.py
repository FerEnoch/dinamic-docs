import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

CLI = Path(__file__).with_name('run_adjudicacion.py').resolve()
KINDS = ('informe', 'resolucion', 'notificacion', 'appe')
CASE = 'DEMO-ADJ-0001'
DRAFT = 'BORRADOR SINTÉTICO'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
OD = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
NS = {'w': W}
SPLIT = '<w:tbl><w:tr><w:tc><w:p><w:r><w:rPr><w:b/></w:rPr><w:t xml:space="preserve">antes {LOTE_</w:t></w:r><w:r><w:rPr><w:i/></w:rPr><w:t xml:space="preserve">MANZ} después </w:t></w:r></w:p></w:tc></w:tr></w:tbl>'


def paragraph(text):
    return f'<w:p><w:r><w:t>{text}</w:t></w:r></w:p>'


class AdjudicacionTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.output = self.root / 'output'
        self.catalog = self.root / 'catalog.json'
        local = lambda kind: {'local': f'{kind}.docx', 'ignored': 'not a source'}
        self.catalog.write_text(json.dumps({'adjudicacion': {k: local(k) for k in KINDS},
                                            'acta_consejo': local('acta_consejo')}))
        for kind in (*KINDS, 'acta_consejo'):
            self.template(kind)

    def template(self, kind, *, macro=False, external=False, unknown=False):
        content = paragraph('Acta base' if kind == 'acta_consejo' else '{NUMERO_EXPTE}')
        if kind == 'informe':
            content += SPLIT
        if unknown:
            content += paragraph('{NO_EXISTE}')
        with ZipFile(self.root / f'{kind}.docx', 'w') as z:
            z.writestr('[Content_Types].xml', f'<Types xmlns="{CT}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/></Types>')
            z.writestr('_rels/.rels', f'<Relationships xmlns="{REL}"><Relationship Id="main" Type="{OD}/officeDocument" Target="word/document.xml"/></Relationships>')
            link = f'<Relationship Id="external" Type="{OD}/hyperlink" TargetMode="External" Target="https://example.invalid/"/>' if external else ''
            z.writestr('word/_rels/document.xml.rels', f'<Relationships xmlns="{REL}"><Relationship Id="header" Type="{OD}/header" Target="header1.xml"/>{link}</Relationships>')
            header = '' if kind == 'acta_consejo' else '{NUMERO_EXPTE}'
            z.writestr('word/header1.xml', f'<w:hdr xmlns:w="{W}">{paragraph(header)}</w:hdr>')
            z.writestr('word/document.xml', f'<w:document xmlns:w="{W}" xmlns:r="{OD}" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" mc:Ignorable="w14"><w:body>{content}<w:sectPr><w:headerReference w:type="default" r:id="header"/></w:sectPr></w:body></w:document>')
            if macro:
                z.writestr('word/vbaProject.bin', b'synthetic macro indicator')

    def run_proof(self):
        return subprocess.run([sys.executable, '-B', str(CLI), '--catalog', str(self.catalog),
                               '--output', str(self.output)], capture_output=True, text=True)

    def snapshot(self):
        return {str(p.relative_to(self.output)): p.read_bytes() if p.is_file() else None
                for p in self.output.rglob('*')}

    def success(self, revision):
        folder = self.output / f'revision-{revision:03d}'
        result = self.run_proof()
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0,
            f'{DRAFT} | {CASE}\nRevisión: {folder}\nActa: {self.output / "acta_consejo.docx"}\n'
            f'Historial: {self.output / "historial.json"}\n', ''))
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(f'{k}.docx' for k in KINDS))
        for kind in KINDS:
            with ZipFile(folder / f'{kind}.docx') as z, ZipFile(self.root / f'{kind}.docx') as original:
                self.assertEqual(z.namelist(), original.namelist())
                for part in set(z.namelist()) - {'word/document.xml', 'word/header1.xml'}:
                    self.assertEqual(z.read(part), original.read(part))
                xml = z.read('word/document.xml')
                body = ET.fromstring(xml).find('w:body', NS)
                self.assertEqual([t.text for t in body.findall('w:p/w:r/w:t', NS)], [f'{DRAFT} — {CASE}', CASE])
                self.assertEqual(ET.fromstring(z.read('word/header1.xml')).find('.//w:t', NS).text, CASE)
                self.assertIn(b'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml"', xml)
                self.assertIn(b'mc:Ignorable="w14"', xml)
                if kind == 'informe':
                    first, last = body.findall('w:tbl/w:tr/w:tc/w:p/w:r', NS)
                    self.assertIsNotNone(first.find('w:rPr/w:b', NS))
                    self.assertIsNotNone(last.find('w:rPr/w:i', NS))
                    self.assertEqual([r.find('w:t', NS).text for r in (first, last)],
                                     ['antes lote DEMO-999, manzana FICCIÓN', ' después '])
                    for run in (first, last):
                        self.assertEqual(run.find('w:t', NS).get('{http://www.w3.org/XML/1998/namespace}space'), 'preserve')
        self.assertEqual(json.loads((self.output / 'historial.json').read_text()), {CASE: {'estado': DRAFT}})
        with ZipFile(self.output / 'acta_consejo.docx') as acta:
            body = ET.fromstring(acta.read('word/document.xml')).find('w:body', NS)
            self.assertEqual([t.text for t in body.findall('w:p/w:r/w:t', NS)],
                             ['Acta base', f'{DRAFT} — {CASE} — lote DEMO-999, manzana FICCIÓN'])
            self.assertEqual(list(body)[-1].tag, f'{{{W}}}sectPr')

    def test_two_revisions(self):
        self.success(1)
        first = self.snapshot()
        self.assertEqual(len(first), 7)
        self.success(2)
        second = self.snapshot()
        self.assertEqual(len(second), 12)
        self.assertEqual({path: second[path] for path in first}, first)

    def test_invalid_inputs_leave_previous_outputs_and_revision_number_unchanged(self):
        self.success(1)
        first = self.snapshot()
        for kind, setup, message in (
            ('resolucion', {'macro': True}, 'DOCX inválido o con macros'),
            ('notificacion', {'external': True}, 'relaciones externas no permitidas'),
            ('acta_consejo', {'unknown': True}, 'marcador sin valor sintético: {NO_EXISTE}'),
            ('appe', None, 'DOCX inválido o con macros'),
        ):
            with self.subTest(kind=kind):
                if setup is None:
                    (self.root / f'{kind}.docx').write_bytes(b'not a docx')
                else:
                    self.template(kind, **setup)
                result = self.run_proof()
                self.assertEqual((result.returncode, result.stdout, result.stderr),
                                 (1, '', f'error: {kind}: {message}\n'))
                self.assertEqual(self.snapshot(), first)
                self.template(kind)
        self.success(2)

    def test_unrelated_output_is_not_overwritten(self):
        self.output.mkdir()
        (self.output / 'acta_consejo.docx').write_bytes(b'unrelated file')
        first = self.snapshot()
        result = self.run_proof()
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, '', 'error: la salida no es una carpeta de esta prueba\n'))
        self.assertEqual(self.snapshot(), first)


if __name__ == '__main__':
    unittest.main()
