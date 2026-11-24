from hashlib import sha256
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
ROLES = sorted((*KINDS, 'acta_consejo'))
CASE = 'DEMO-ADJ-0001'
DRAFT = 'BORRADOR SINTÉTICO'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
OD = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
NS = {'w': W}
TITLE = 'Sra.'
PERSON = 'Luna Ejemplo Ficticia'
IDENTITY = f'la {TITLE} {PERSON}, D.N.I. N° FIC-000'
SIGNER = 'Eco Simulado, D.N.I. N° FIC-001'
POSSESSION = ('Que el inmueble es ocupado por {ADJ_PERS}{GRUPO_FLIAR}, quedando acreditada'
              '{ANT_CONSTATACION%s}{ACRED_POSESION_DOCUMENTACION%s} la posesión efectiva')
SOCIAL = 'se agrega informe social {DEL_DE_LOS_OCUPANTE_S}, con planilla de datos'
CENTERED = '<w:p><w:pPr><w:tabs><w:tab w:val="center" w:pos="4320"/></w:tabs><w:jc w:val="center"/></w:pPr>'
LETTERHEAD = (CENTERED + '<w:r><w:tab/><w:t>Municipalidad de prueba</w:t></w:r></w:p>'
              + CENTERED + '<w:r><w:rPr><w:b/></w:rPr><w:tab/><w:t>Ente autárquico ficticio</w:t><w:br/></w:r>'
              '<w:r><w:t xml:space="preserve"> Línea de prueba </w:t></w:r></w:p>'
              + CENTERED + '<w:r><w:t>2026 | Santa Fe Ciudad</w:t></w:r></w:p>'
              '<w:p><w:pPr><w:jc w:val="right"/></w:pPr>'
              '<w:r><w:t>RESOLUCIÓN Nº</w:t><w:tab/><w:t>____</w:t></w:r></w:p>')
RESOLUTION_CASE = ('<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>Expte:</w:t><w:tab/><w:t>{NUMERO_</w:t></w:r>'
                   '<w:r><w:rPr><w:i/></w:rPr><w:t xml:space="preserve">EXPTE} </w:t></w:r></w:p>')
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
        self.models = self.root / 'plantillas'
        self.models.mkdir()
        local = lambda kind: {'local': f'plantillas/{kind}.docx', 'ignored': 'not a source'}
        self.catalog.write_text(json.dumps({'adjudicacion': {k: local(k) for k in KINDS},
                                            'acta_consejo': local('acta_consejo')}))
        for kind in ROLES:
            self.template(kind)

    def template(self, kind, *, macro=False, external=False, unknown=False, year=2026):
        acta = kind == 'acta_consejo'
        letterhead = LETTERHEAD.replace('2026 |', f'{year} |')
        content = letterhead + RESOLUTION_CASE if kind == 'resolucion' else paragraph('Acta base' if acta else '{NUMERO_EXPTE}')
        if kind == 'informe':
            content += paragraph('Que el informe indica que {ANTEC_INFO} respecto al lote en cuestión{ANTEC_DOCS_FS}.-')
            content += paragraph(POSSESSION % ('', '') + '.-')
            content += paragraph(f'Que, {{INFO_SOC}}{SOCIAL} a fs. {{FS_PLANILLA_SOCIAL}}{{CROQUIS}}.-')
            content += paragraph('Que, a fs. {CONFOR_FS}, {FIRMANTES}, {RESIDENCIA} en la vivienda en cuestión, '
                                 '{MANIFESTACION} su conformidad a favor de {ADJ_NyA}.-') + SPLIT
        elif kind == 'resolucion':
            content += paragraph('Que el informe indica que {ANTEC_INFO} respecto del lote en cuestión.')
            content += paragraph(POSSESSION % ('_RESOL', '_RESOL') + '.')
            content += paragraph('Que, ' + SOCIAL.replace('DEL_DE_LOS_OCUPANTE_S', 'DEL_DE-LOS_OCUPANTE-S') + '{CROQUIS_RESOL}.')
            content += paragraph('{CONFOR_PFO_RESOL}')
            content += paragraph('Adjudicar a favor de {ADJ_PERS_FINAL} el inmueble.')
        elif kind == 'notificacion':
            content += paragraph('{SR_SRA_ADJ_GENERO}: {ADJ_NyA}')
            content += paragraph('Se informa a Ud{S}. que {EL_LA_BENEF_GENERO} ocupa{N} el lote y queda{N} {O_A_ADJ_GENERO}.-')
        elif kind == 'appe':
            content += paragraph('Comparece {ADJ_PERS_FINAL_APPE} de acuerdo al expediente.')
        if unknown:
            content += paragraph('{NO_EXISTE}')
        with ZipFile(self.models / f'{kind}.docx', 'w') as z:
            numbering = '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>' if acta else ''
            z.writestr('[Content_Types].xml', f'<Types xmlns="{CT}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>{numbering}</Types>')
            z.writestr('_rels/.rels', f'<Relationships xmlns="{REL}"><Relationship Id="main" Type="{OD}/officeDocument" Target="word/document.xml"/></Relationships>')
            link = f'<Relationship Id="external" Type="{OD}/hyperlink" TargetMode="External" Target="https://example.invalid/"/>' if external else ''
            if acta:
                link += f'<Relationship Id="numbering" Type="{OD}/numbering" Target="numbering.xml"/>'
                z.writestr('word/numbering.xml', f'<w:numbering xmlns:w="{W}"/>')
            z.writestr('word/_rels/document.xml.rels', f'<Relationships xmlns="{REL}"><Relationship Id="header" Type="{OD}/header" Target="header1.xml"/>{link}</Relationships>')
            header = letterhead if kind == 'resolucion' else paragraph('' if acta else '{NUMERO_EXPTE}')
            z.writestr('word/header1.xml', f'<w:hdr xmlns:w="{W}">{header}</w:hdr>')
            z.writestr('word/document.xml', f'<w:document xmlns:w="{W}" xmlns:r="{OD}" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" mc:Ignorable="w14"><w:body>{content}<w:sectPr><w:headerReference w:type="default" r:id="header"/></w:sectPr></w:body></w:document>')
            if macro:
                z.writestr('word/vbaProject.bin', b'synthetic macro indicator')

    def run_proof(self, output=None):
        return subprocess.run([sys.executable, '-B', str(CLI), '--catalog', str(self.catalog),
                               '--output', str(self.output if output is None else output)], capture_output=True, text=True)

    def snapshot(self):
        return {str(p.relative_to(self.output)): p.read_bytes() if p.is_file() else None
                for p in self.output.rglob('*')}

    def success(self, revision):
        folder = self.output / f'revision-{revision:03d}'
        result = self.run_proof()
        report = ''.join(f'ok: {role}\n' for role in ROLES)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0,
            f'{report}{DRAFT} | {CASE}\nRevisión: {folder}\nActa: {self.output / "acta_consejo.docx"}\n'
            f'Historial: {self.output / "historial.json"}\n', ''))
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(f'{k}.docx' for k in KINDS))
        return folder

    def assert_paragraph(self, folder, kind, expected, label):
        with ZipFile(folder / f'{kind}.docx') as doc:
            body = ET.fromstring(doc.read('word/document.xml')).find('w:body', NS)
            paragraphs = [''.join(t.text or '' for t in p.iter(f'{{{W}}}t')) for p in body.findall('w:p', NS)]
        with self.subTest(kind=kind, paragraph=label):
            self.assertTrue(expected in paragraphs, 'missing expected paragraph')

    def check_history(self):
        templates = b''.join((self.models / f'{role}.docx').read_bytes() for role in ROLES)
        acta = (self.output / 'acta_consejo.docx').read_bytes()
        self.assertEqual(json.loads((self.output / 'historial.json').read_text()), {
            CASE: {'estado': DRAFT, 'plantillas': sha256(templates).hexdigest(), 'acta': sha256(acta).hexdigest()},
        })

    def test_corrected_acta_list_and_template_revisions(self):
        self.success(1)
        first = self.snapshot()
        self.assertEqual(len(first), 7)
        self.success(2)
        second = self.snapshot()
        self.assertEqual(len(second), 12)
        self.assertTrue({path: second[path] for path in first} == first, 'first revision, acta or history changed')
        with self.subTest(check='initial template revision'):
            self.check_history()
        with ZipFile(self.output / 'acta_consejo.docx') as acta:
            body = ET.fromstring(acta.read('word/document.xml')).find('w:body', NS)
            self.assertEqual([p.tag for p in body], [f'{{{W}}}p', f'{{{W}}}p', f'{{{W}}}sectPr'])
            self.assertEqual(body[0].find('w:r/w:t', NS).text, 'Acta base')
            with self.subTest(structure='tab'):
                self.assertIsNotNone(body[1].find('w:r/w:tab', NS), 'expected an expediente tab in the acta entry')
            with self.subTest(structure='list'):
                numbering = ET.fromstring(acta.read('word/numbering.xml'))
                num_id = body[1].find('w:pPr/w:numPr/w:numId', NS)
                self.assertIsNotNone(num_id, 'expected a list item in the acta')
                num = numbering.find(f'w:num[@w:numId="{num_id.get(f"{{{W}}}val")}"]/w:abstractNumId', NS)
                self.assertIsNotNone(num, 'missing list numbering relationship')
                self.assertIsNotNone(numbering.find(f'w:abstractNum[@w:abstractNumId="{num.get(f"{{{W}}}val")}"]/w:lvl/w:numFmt', NS))
        self.assert_paragraph(self.output, 'acta_consejo',
            f'Expte:{CASE} — Expediente ficticio de Adjudicación. Según el informe de regularización ficticio, no se '
            'registran antecedentes de adjudicación. Se pretende la Regularización Dominial del inmueble identificado '
            'como lote DEMO-999, manzana FICCIÓN, de la vecinal denominada “Barrio Imaginario”, con las medidas, '
            'superficie y linderos que surgen del plano de mensura ficticia Nº PL-FIC-000; se aconseja adjudicar dicho '
            f'inmueble a favor de su actual ocupante, {IDENTITY}, para así, una vez cancelado el precio de venta, '
            f'proceder al otorgamiento de la Escritura Pública traslativa de dominio. ({DRAFT})', 'expediente')

        self.template('resolucion', year=2027)  # Edit the .local copy in the template folder.
        third = self.success(3)
        revised = self.snapshot()
        self.assertEqual(len(revised), 17)
        self.assertTrue(all(revised[path] == raw for path, raw in second.items() if path != 'historial.json'),
                        'previous drafts or the single acta changed')
        self.assertNotEqual(revised['historial.json'], second['historial.json'])
        self.check_history()
        with ZipFile(third / 'resolucion.docx') as draft, ZipFile(self.models / 'resolucion.docx') as model:
            self.assertTrue(draft.read('word/header1.xml') == model.read('word/header1.xml'), 'edited header not preserved')
        self.assert_paragraph(third, 'resolucion', '2027 | Santa Fe Ciudad', 'edited legend')

    def test_corrected_singular_honorifics(self):
        folder = self.success(1)
        self.assert_paragraph(folder, 'notificacion', f'{TITLE}: {PERSON}', 'single honorific')
        self.assert_paragraph(folder, 'notificacion', 'Se informa a Ud. que la beneficiaria ocupa el lote y queda notificada.-', 'singular notification')
        self.assert_paragraph(folder, 'resolucion', f'Adjudicar a favor de {IDENTITY}, con domicilio ficticio en '
                              'Calle Imaginaria 000, el inmueble.', 'adjudicataria')
        self.assert_paragraph(folder, 'appe', f'Comparece {IDENTITY}, con domicilio ficticio, de acuerdo al expediente.', 'appearance')

    def test_corrected_model_joins(self):
        folder = self.success(1)
        for kind, evidence, antecedent, social in (
            ('informe', ' de fs. DEMO-12 y demás documentación adjunta a fs. DEMO-13',
             'al lote en cuestión (vid. fs. DEMO-03)',
             'a fs. DEMO-11, se agrega informe social de los ocupantes, con planilla de datos a fs. DEMO-10, '
             'y con croquis de relevamiento de la vivienda a fs. DEMO-14.-'),
            ('resolucion', ' y demás documentación adjunta', 'del lote en cuestión',
             'se agrega informe social de los ocupantes, con planilla de datos, y con croquis de relevamiento de la vivienda.'),
        ):
            with self.subTest(kind=kind):
                end = '.-' if kind == 'informe' else '.'
                self.assert_paragraph(folder, kind, f'Que el inmueble es ocupado por {IDENTITY}, quien reside junto a '
                                      'su grupo familiar ficticio, quedando acreditada mediante anterior constatación'
                                      f'{evidence} la posesión efectiva{end}', 'possession')
                self.assert_paragraph(folder, kind, 'Que el informe indica que no se registran antecedentes de '
                                      f'adjudicación respecto {antecedent}{end}', 'antecedents')
                self.assert_paragraph(folder, kind, f'Que, {social}', 'social report')

    def test_corrected_conformity_identifies_signer(self):
        folder = self.success(1)
        person = f'{SIGNER}, quien también reside en la vivienda en cuestión, manifiesta su conformidad'
        self.assert_paragraph(folder, 'informe', f'Que, a fs. DEMO-04, {person} a favor de la {TITLE} {PERSON}.-', 'conformity')
        self.assert_paragraph(folder, 'resolucion', f'Que {person} respecto a la continuidad de los trámites tendientes '
                              'a la Regularización Dominial del inmueble, y al correspondiente otorgamiento de la '
                              f'Escritura Pública traslativa de dominio, a favor de la {TITLE} {PERSON}.', 'conformity')

    def test_corrected_letterhead_order_and_draft_label(self):
        folder = self.success(1)
        kind = 'resolucion.docx'
        with ZipFile(folder / kind) as draft, ZipFile(self.models / kind) as model:
            self.assertTrue(draft.namelist() == model.namelist(), 'DOCX parts changed')
            for part in set(model.namelist()) - {'word/document.xml'}:
                self.assertTrue(draft.read(part) == model.read(part), 'resolution non-body part changed')
            body = ET.fromstring(draft.read('word/document.xml')).find('w:body', NS)
            original = ET.fromstring(model.read('word/document.xml')).find('w:body', NS)
            with self.subTest(rule='institutional lines stay separate'):
                self.assertTrue([ET.tostring(p) for p in body[:2]] == [ET.tostring(p) for p in original[:2]],
                                'centered institutional paragraphs, tabs, breaks or whitespace changed')
            with self.subTest(rule='year legend stays above the resolution number'):
                self.assertTrue([ET.tostring(p) for p in body[2:4]] == [ET.tostring(p) for p in original[2:4]],
                                'year legend or resolution number changed position or structure')
            expected_case = original[4]
            lead, tail = expected_case.findall('w:r/w:t', NS)[1:]
            lead.text, tail.text = CASE, ' '
            self.assertTrue(ET.tostring(body[4]) == ET.tostring(expected_case), 'case marker changed run structure')
            self.assertEqual(len(body), len(original) + 1)
            self.assertTrue(body[-2].find('w:r/w:t', NS).text == f'{DRAFT} — {CASE}', 'draft label is not trailing')
            self.assertTrue(ET.tostring(body[-1]) == ET.tostring(original[-1]), 'section properties changed')

    def test_split_runs_and_other_docx_parts_preserved(self):
        folder = self.success(1)
        for kind in ('informe', 'notificacion', 'appe'):
            with ZipFile(folder / f'{kind}.docx') as z, ZipFile(self.models / f'{kind}.docx') as original:
                self.assertTrue(z.namelist() == original.namelist(), 'DOCX parts changed')
                for part in set(z.namelist()) - {'word/document.xml', 'word/header1.xml'}:
                    self.assertTrue(z.read(part) == original.read(part), 'non-story member changed')
                xml = z.read('word/document.xml')
                self.assertIn(b'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml"', xml)
                self.assertIn(b'mc:Ignorable="w14"', xml)
                self.assertEqual(ET.fromstring(z.read('word/header1.xml')).find('.//w:t', NS).text, CASE)
                body = ET.fromstring(xml).find('w:body', NS)
                self.assertTrue([t.text for t in body.findall('w:p/w:r/w:t', NS)][:2] == [f'{DRAFT} — {CASE}', CASE],
                                'leading draft label or case marker changed')
                if kind == 'informe':
                    first, last = body.findall('w:tbl/w:tr/w:tc/w:p/w:r', NS)
                    self.assertIsNotNone(first.find('w:rPr/w:b', NS))
                    self.assertIsNotNone(last.find('w:rPr/w:i', NS))
                    self.assertTrue([r.find('w:t', NS).text for r in (first, last)] ==
                                    ['antes lote DEMO-999, manzana FICCIÓN', ' después '], 'split marker whitespace changed')
                    for run in (first, last):
                        self.assertEqual(run.find('w:t', NS).get('{http://www.w3.org/XML/1998/namespace}space'), 'preserve')

    def test_invalid_inputs_leave_previous_outputs_and_revision_number_unchanged(self):
        self.success(1)
        first = self.snapshot()
        valid_catalog = self.catalog.read_text()
        absent = self.root / 'no-creada'
        for kind, check, message in (
            ('informe', 'missing', 'falta el archivo; revisá la ruta .local del catálogo'),
            ('informe', 'extension', 'extensión distinta de .docx; guardá la plantilla como .docx en Writer'),
            ('resolucion', 'macro', 'contenido habilitado para macros; guardá una copia .docx sin macros'),
            ('notificacion', 'external', 'relación externa no permitida; quitá el vínculo externo en Writer'),
            ('acta_consejo', 'unknown', 'marcador desconocido {NO_EXISTE}; restaurá el token exacto del modelo'),
            ('appe', 'unreadable', 'paquete DOCX ilegible o inválido; reabrí y guardá una copia .docx válida'),
        ):
            path = self.models / f'{kind}.docx'
            valid_template = path.read_bytes()
            if check in ('missing', 'extension'):
                invalid = 'ausente.docx' if check == 'missing' else f'{kind}.docm'
                if check == 'extension':
                    (self.models / invalid).write_bytes(valid_template)
                self.catalog.write_text(valid_catalog.replace(path.name, invalid))
            elif check == 'unreadable':
                path.write_bytes(b'not a docx')
            else:
                self.template(kind, **{check: True})
            report = ''.join(f'error: {role}: {message}\n' if role == kind else f'ok: {role}\n' for role in ROLES)
            for output in (absent, self.output):
                with self.subTest(check=check, existing=output == self.output):
                    result = self.run_proof(output)
                    self.assertFalse(absent.exists(), 'a rejected input created an output folder')
                    self.assertTrue(self.snapshot() == first, 'a rejected input changed the previous outputs')
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (1, '', report))
            self.catalog.write_text(valid_catalog)
            path.write_bytes(valid_template)  # Restore the fixture including its ZIP timestamps.
        self.success(2)

    def test_unrelated_output_is_not_overwritten(self):
        self.success(1)
        (self.output / 'acta_consejo.docx').write_bytes(b'unrelated file')
        first = self.snapshot()
        result = self.run_proof()
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, '', 'error: la salida no es una carpeta de esta prueba\n'))
        self.assertEqual(self.snapshot(), first)


if __name__ == '__main__':
    unittest.main()
