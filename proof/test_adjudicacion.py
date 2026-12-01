from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

CLI = Path(__file__).with_name('run_adjudicacion.py').resolve()
KINDS = ('informe', 'resolucion', 'notificacion', 'appe')
ROLES = sorted((*KINDS, 'acta_consejo'))
CASE = 'DEMO-ADJ-0001'
ESC_CASE = 'DEMO-ESC-0001'
DRAFT = 'BORRADOR SINTÉTICO'
LABEL = f'{DRAFT} — {CASE}'
MIME = 'application/vnd.oasis.opendocument.text'
NS = {p: f'urn:oasis:names:tc:opendocument:xmlns:{p}:1.0' for p in ('office', 'style', 'text', 'table', 'manifest')}
NS.update(xlink='http://www.w3.org/1999/xlink', fo='urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0')
XMLNS = ' '.join(f'xmlns:{p}="{uri}"' for p, uri in NS.items())
TEXT = f'{{{NS["text"]}}}'
TITLE = 'Sra.'
PERSON = 'EJEMPLO FICTICIA, Luna'
IDENTITY = f'la {TITLE} {PERSON}, D.N.I. N° FIC-000'
DETAILS = f'{IDENTITY}, CUIL N° FIC-C000, apellido materno Modelo, de estado civil soltera'
SIGNER = 'el Sr. SIMULADO, Eco, D.N.I. N° FIC-001'
POSSESSION = ('Que el inmueble es ocupado por {ADJ_PERS}{GRUPO_FLIAR}, quedando acreditada'
              '{ANT_CONSTATACION%s}{ACRED_POSESION_DOCUMENTACION%s} la posesión efectiva')
SOCIAL = 'se agrega informe social {DEL_DE_LOS_OCUPANTE_S}, con planilla de datos'
LETTERHEAD = ('<text:p text:style-name="Center">Municipalidad de prueba</text:p>'
              '<text:p text:style-name="Center"><text:span text:style-name="Bold">Ente autárquico ficticio</text:span>'
              '<text:line-break/><text:s text:c="2"/>Línea de prueba</text:p>'
              '<text:p text:style-name="Center">2026 | Santa Fe Ciudad</text:p>')
RESOLUTION_CASE = ('<text:p><text:span text:style-name="Bold">Expte:<text:tab/>{NUMERO_</text:span>'
                   '<text:span text:style-name="Italic">EXPTE} </text:span></text:p>')
SPLIT = ('<table:table table:name="Demo"><table:table-column/><table:table-row>'
         '<table:table-cell office:value-type="string"><text:p>'
         '<text:span text:style-name="Bold">antes {LOTE_</text:span>'
         '<text:span text:style-name="Italic">MANZ} después </text:span><text:s/><text:tab/>fin'
         '</text:p></table:table-cell></table:table-row></table:table>')


def paragraph(text):
    return f'<text:p>{text}</text:p>'


def body(archive):
    return ET.fromstring(archive.read('content.xml')).find('office:body/office:text', NS)


class AdjudicacionTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.output = self.root / 'output'
        self.catalog = self.root / 'catalog.json'
        self.models = self.root / 'plantillas'
        self.models.mkdir()
        local = lambda kind: {'local': f'plantillas/{kind}.odt', 'ignored': 'not a source'}
        self.catalog.write_text(json.dumps({'adjudicacion': {k: local(k) for k in KINDS},
                                            'acta_consejo': local('acta_consejo')}))
        for kind in ROLES:
            self.template(kind)

    def template(self, kind, *, macro=False, external=False, unknown=False, year=2026, mime=MIME,
                 domicile=None, static_list=False):
        acta = kind == 'acta_consejo'
        letterhead = LETTERHEAD.replace('2026 |', f'{year} |')
        content = paragraph('{NUMERO_EXPTE}')
        if acta:
            content = '<text:sequence-decls/>' + paragraph('Acta base') + paragraph('Temario ficticio')
        elif kind == 'resolucion':
            content = paragraph('RESOLUCIÓN Nº<text:tab/>____') + RESOLUTION_CASE
        if not acta:
            content += paragraph('Carátula: {CARATULA_EXPTE}; inmueble: {LOTE_MANZ}; notificación: {LOTE_MANZ_NOTIFICACION}; docApp-{RESPONSABLE}')
        if kind == 'informe':
            content += paragraph('Que el informe indica que {ANTEC_INFO} respecto al lote en cuestión{ANTEC_DOCS_FS}.-')
            content += paragraph('Que, respecto al lote en cuestión, {ANTEC_INFO}, a favor de {ANTEC_ANT_ADJ}'
                                 '{ANTEC_DOCS_FS}{SIT_PAGO}.-')
            content += paragraph(POSSESSION % ('', '') + '.-')
            content += paragraph(f'Que, {{INFO_SOC}}{SOCIAL} a fs. {{FS_PLANILLA_SOCIAL}}{{CROQUIS}}.-')
            content += paragraph('Que, a fs. {CONFOR_FS}, {FIRMANTES}, {RESIDENCIA} en la vivienda en cuestión, '
                                 '{MANIFESTACION} su conformidad a favor de {ADJ_NyA}.-') + SPLIT
            content += paragraph('Adjudicar a favor de {ADJ_PERS_FINAL} según el informe.')
        elif kind == 'resolucion':
            content += paragraph('Que el informe indica que {ANTEC_INFO} respecto del lote en cuestión.')
            content += paragraph('Que, respecto al lote en cuestión, {ANTEC_INFO}, a favor de {ANTEC_ANT_ADJ}{SIT_PAGO}.')
            content += paragraph(POSSESSION % ('_RESOL', '_RESOL') + '.')
            content += paragraph('Que, ' + SOCIAL.replace('DEL_DE_LOS_OCUPANTE_S', 'DEL_DE-LOS_OCUPANTE-S') + '{CROQUIS_RESOL}.')
            content += paragraph('{CONFOR_PFO_RESOL}') + paragraph('Por ello:')
            if static_list:
                content += ('<text:list text:style-name="LeadNumber">'
                            '<text:list-item><text:p text:style-name="Numbered">Fundamento de prueba.</text:p></text:list-item>'
                            '<text:list-item><text:p text:style-name="Numbered">Otro fundamento.</text:p></text:list-item>'
                            '</text:list>')
            content += paragraph('Se resuelve:') + paragraph('Adjudicar a favor de <text:span>{ADJ_PERS_FINAL}</text:span> el inmueble.')
            content += paragraph('Se dispone que {EL_LA_ADJUD_GENERO} quede{N} {O_A_ADJ_GENERO}.')
            content += paragraph('Hágase saber {AL_A-LA_ADJUD_GENERO}.')
        elif kind == 'notificacion':
            content += paragraph('{SR_SRA_ADJ_GENERO}: {ADJ_NyA}')
            content += paragraph('Se informa a Ud{S}. que {EL_LA_BENEF_GENERO} ocupa{N} el lote y queda{N} {O_A_ADJ_GENERO}.-')
            content += paragraph('Adjudicar a favor de {ADJ_PERS_FINAL} el inmueble.')
            content += paragraph('Hágase saber {AL_A_LA_ADJUD_GENERO}.')
        elif kind == 'appe':
            content = ('<text:sequence-decls/><text:list text:style-name="LeadNumber"><text:list-item>'
                       '<text:p text:style-name="Numbered"/></text:list-item></text:list>' + content)
            content += paragraph('Comparece{N} {ADJ_PERS_FINAL_APPE} de acuerdo al expediente.')
        header = letterhead if kind == 'resolucion' else paragraph('' if acta else '{NUMERO_<text:span>EXPTE}</text:span>')
        footer = paragraph('{NO_<text:span>EXISTE}</text:span>' if unknown else
                           '{NUMERO_EXPTE}' if kind in ('informe', 'notificacion', 'appe') else 'Pie de prueba')
        if domicile == 'body':
            content += paragraph('DOMICILIO de prueba')
        elif domicile == 'header':
            header += paragraph('Domi<text:span>CILIO</text:span> de prueba')
        if external:
            footer += paragraph('<text:a xlink:type="simple" xlink:href="https://example.invalid/">Vínculo</text:a>')
        numbering = ('<style:style style:name="Numbered" style:family="paragraph" style:list-style-name="LeadNumber"/>'
                     '<text:list-style style:name="LeadNumber"><text:list-level-style-number text:level="1" style:num-format="1"/>'
                     '</text:list-style>') if kind == 'appe' or static_list else ''
        files = {
            'content.xml': (f'<office:document-content {XMLNS} office:version="1.3">'
                            f'<office:body><office:text>{content}</office:text></office:body></office:document-content>'),
            'styles.xml': (f'<office:document-styles {XMLNS} office:version="1.3"><office:styles>'
                           '<style:style style:name="Bold" style:family="text"><style:text-properties fo:font-weight="bold"/></style:style>'
                           '<style:style style:name="Italic" style:family="text"><style:text-properties fo:font-style="italic"/></style:style>'
                           '<style:style style:name="Center" style:family="paragraph"><style:paragraph-properties fo:text-align="center"/></style:style>'
                           f'{numbering}</office:styles><office:automatic-styles><style:page-layout style:name="Page">'
                           '<style:page-layout-properties/></style:page-layout></office:automatic-styles>'
                           '<office:master-styles><style:master-page style:name="Standard" style:page-layout-name="Page">'
                           f'<style:header>{header}</style:header><style:footer>{footer}</style:footer>'
                           '</style:master-page></office:master-styles></office:document-styles>'),
            'meta.xml': f'<office:document-meta {XMLNS} office:version="1.3"><office:meta/></office:document-meta>',
        }
        entries = {'/': MIME, **dict.fromkeys(files, 'text/xml')}
        if macro:
            files['Scripts/python/synthetic.py'] = '# synthetic script payload indicator'
            entries['Scripts/python/synthetic.py'] = 'application/binary'
        manifest = ''.join(f'<manifest:file-entry manifest:full-path="{path}" manifest:media-type="{media}"/>'
                           for path, media in entries.items())
        with ZipFile(self.models / f'{kind}.odt', 'w', compression=ZIP_DEFLATED) as z:
            z.writestr('mimetype', mime, compress_type=ZIP_STORED)
            for name, raw in files.items():
                z.writestr(name, raw)
            z.writestr('META-INF/manifest.xml', f'<manifest:manifest {XMLNS} manifest:version="1.3">{manifest}</manifest:manifest>')

    def run_proof(self, output=None, *, flags=()):
        return subprocess.run([sys.executable, '-B', str(CLI), '--catalog', str(self.catalog),
                               '--output', str(self.output if output is None else output), *flags], capture_output=True, text=True)

    def snapshot(self):
        return {str(p.relative_to(self.output)): p.read_bytes() if p.is_file() else None
                for p in self.output.rglob('*')}

    def success(self, revision, *flags):
        folder = self.output / f'revision-{revision:03d}'
        result = self.run_proof(flags=flags)
        report = ''.join(f'ok: {role}\n' for role in ROLES)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0,
            f'{report}{DRAFT} | {CASE}\nRevisión: {folder}\nActa: {self.output / "acta_consejo.odt"}\n'
            f'Historial: {self.output / "historial.json"}\n', ''))
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(f'{k}.odt' for k in KINDS))
        return folder

    def paragraphs(self, folder, kind):
        with ZipFile(folder / f'{kind}.odt') as doc:
            return [''.join(p.itertext()) for p in body(doc).findall('text:p', NS)]

    def assert_paragraph(self, folder, kind, expected, label):
        with self.subTest(kind=kind, paragraph=label):
            self.assertTrue(expected in self.paragraphs(folder, kind), 'missing expected paragraph')

    def check_history(self):
        templates = b''.join((self.models / f'{role}.odt').read_bytes() for role in ROLES)
        acta = (self.output / 'acta_consejo.odt').read_bytes()
        records = json.loads((self.output / 'historial.json').read_text(), object_pairs_hook=list)
        self.assertEqual([case for case, _ in records], [CASE])
        self.assertEqual(dict(records[0][1]), {
            'estado': DRAFT, 'plantillas': sha256(templates).hexdigest(), 'acta': sha256(acta).hexdigest(),
        })

    def check_unchanged_rerun(self, *flags):
        first = self.snapshot()
        self.assertEqual(len(first), 7)
        self.success(2, *flags)
        second = self.snapshot()
        self.assertEqual(len(second), 12)
        self.assertTrue({path: second[path] for path in first} == first, 'first revision, acta or history changed')
        for kind in KINDS:
            with self.subTest(role=kind):
                self.assertTrue(first[f'revision-001/{kind}.odt'] == second[f'revision-002/{kind}.odt'],
                                'repeated draft differs')
        return second

    def test_reference_singular_shape(self):
        folder = self.success(1)
        for kind in KINDS:
            text = ' '.join(self.paragraphs(folder, kind))
            checks = {'expediente': f'{CASE} (NI)', 'inmueble': 'lote Nº DEMO-999 de la manzana Nº FICCIÓN'}
            if kind != 'resolucion':
                checks['carátula'] = 'Regularización dominial Lote DEMO-999, Manzana FICCIÓN-EJEMPLO FICTICIA Luna.-'
            if kind == 'informe':
                checks['initials'] = 'docApp-AF'
            if kind == 'notificacion':
                checks['salutation'] = 'Señora: EJEMPLO FICTICIA, Luna'
            for field, expected in checks.items():
                with self.subTest(kind=kind, field=field):
                    self.assertIn(expected, text)

    def test_reference_shapes_and_mixed_pair(self):
        folder = self.success(1, '--genero', 'mixto', '--plural')
        for kind in KINDS:
            ps = self.paragraphs(folder, kind)
            self.assertIn(f'{CASE} (NI)', ''.join(ps))
            if kind != 'resolucion':
                self.assertIn('Regularización dominial Lote DEMO-999, Manzana FICCIÓN-EJEMPLO FICTICIO-MUESTRA FICTICIA.-', ''.join(ps))
            self.assertIn('lote Nº DEMO-999 de la manzana Nº FICCIÓN', ''.join(ps))
            self.assertNotIn('domicilio', ''.join(ps).lower())
        self.assert_paragraph(folder, 'notificacion', 'Señores: EJEMPLO FICTICIO, Sol y MUESTRA FICTICIA, Alba', 'salutation')
        self.assert_paragraph(folder, 'notificacion', 'Se informa a Uds. que los beneficiarios ocupan el lote y quedan notificados.-', 'mixed agreement')
        for kind in ('informe', 'resolucion', 'appe'):
            text = ' '.join(self.paragraphs(folder, kind))
            self.assertIn('EJEMPLO FICTICIO, Sol', text)
            self.assertIn('MUESTRA FICTICIA, Alba', text)
            self.assertIn('apellido materno Modelo, de estado civil soltero', text)
            self.assertIn('apellido materno Ensayo, de estado civil soltera', text)
        self.assertIn('del Sr. EJEMPLO FICTICIO, Sol y la Sra. MUESTRA FICTICIA, Alba', ' '.join(self.paragraphs(folder, 'informe')))
        for kind in ('informe', 'resolucion'):
            text = ' '.join(self.paragraphs(folder, kind))
            self.assertIn('el Sr. SIMULADO, Eco, D.N.I. N° FIC-001', text)
            self.assertIn(', y demás documentación adjunta', text)
            self.assertIn(', la posesión efectiva', text)
        with ZipFile(self.output / 'acta_consejo.odt') as doc:
            text = ''.join(body(doc).itertext())
            self.assertIn('sus actuales ocupantes, el Sr. EJEMPLO FICTICIO, Sol, D.N.I. N° FIC-000, y '
                          'la Sra. MUESTRA FICTICIA, Alba, D.N.I. N° FIC-002,', text)
            self.assertIn('plano de mensura ficticia Nº PL-FIC-000', text)
            self.assertNotIn('apellido materno', text, 'acta headline must not carry the maternal surname')
            self.assertIn('Ordenanza Nº 11.631.-', text)
            style = ET.fromstring(doc.read('content.xml')).find('office:automatic-styles', NS)
            entry = body(doc)[-2]
            list_style = entry.get(TEXT + 'style-name')
            number = style.find(f'text:list-style[@style:name="{list_style}"]/text:list-level-style-number', NS)
            self.assertIsNotNone(number, 'mixed acta entry is not a numbered list item')
            self.assertEqual(number.get(f'{{{NS["style"]}}}num-format'), '1')
        self.check_unchanged_rerun('--genero', 'mixto', '--plural')
        self.check_history()

    def test_mixed_requires_plural_without_mutation(self):
        for existing in (False, True):
            if existing:
                self.success(1)
            before = self.snapshot()
            result = self.run_proof(flags=('--genero', 'mixto'))
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (2, '', 'usage: run_adjudicacion.py [-h] --output OUTPUT [--catalog CATALOG]\n'
                              '                           [--tramite {adjudicacion,escrituracion}]\n'
                              '                           [--sin-croquis] [--sin-conformidad] [--sin-pago]\n'
                              '                           [--genero {femenino,masculino,mixto}] [--plural]\n'
                              '                           [--personas {1,2,3}]\n'
                              'run_adjudicacion.py: error: --genero mixto requiere --plural\n'))
            self.assertEqual(self.snapshot(), before)
            if not existing:
                self.assertFalse(self.output.exists())
        self.success(2)

    def escrituracion_catalog(self):
        local = lambda kind: {'local': f'plantillas/{kind}.odt', 'ignored': 'not a source'}
        self.catalog.write_text(json.dumps({'adjudicacion': {k: local(k) for k in KINDS},
                                            'escrituracion': {k: local(k) for k in ('informe', 'resolucion', 'appe')},
                                            'acta_consejo': local('acta_consejo')}))

    def test_escrituracion_generates_three_documents_without_acta(self):
        self.escrituracion_catalog()
        folder = self.output / 'revision-001'
        result = self.run_proof(flags=('--tramite', 'escrituracion'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ['appe.odt', 'informe.odt', 'resolucion.odt'])
        self.assertFalse((self.output / 'acta_consejo.odt').exists(), 'escrituración must not write an acta file')
        records = json.loads((self.output / 'historial.json').read_text())
        self.assertEqual(list(records), [ESC_CASE])
        self.assertEqual(set(records[ESC_CASE]), {'estado', 'plantillas'})

    def test_escrituracion_masculine_singular_content(self):
        self.escrituracion_catalog()
        folder = self.output / 'revision-001'
        result = self.run_proof(flags=('--tramite', 'escrituracion', '--genero', 'masculino'))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = ' '.join(self.paragraphs(folder, 'informe'))
        self.assertIn('DEMO-ESC-0001 (NI)', text)
        self.assertIn('Regularización dominial Lote DEMO-999, Mz. FICCIÓN.-', text)
        self.assertIn('del adjudicatario, el Sr. EJEMPLO FICTICIO, Sol, D.N.I. N° FIC-000', text)
        self.assertIn('se encuentra adjudicado por la Municipalidad de Santa Fe mediante resolución ficticia', text)
        self.assertIn('del Sr. EJEMPLO FICTICIO, Sol', text)
        self.assertIn('a favor de la Sra. ANTERIOR, Ficticia', text)
        self.assertIn('Asimismo, comunica que se encuentra cancelado el precio de adjudicación', text)
        self.assertNotIn('domicilio', text.lower())
        appe = ' '.join(self.paragraphs(folder, 'appe'))
        self.assertIn('Comparece el Sr. EJEMPLO FICTICIO, Sol', appe)
        self.assertNotIn('Comparecen', appe)
        self.check_escrituracion_rerun()

    def test_escrituracion_feminine_triple_agreement(self):
        self.escrituracion_catalog()
        folder = self.output / 'revision-001'
        result = self.run_proof(flags=('--tramite', 'escrituracion', '--personas', '3'))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = ' '.join(self.paragraphs(folder, 'informe'))
        self.assertIn('de las adjudicatarias, la Sra. EJEMPLO FICTICIA, Luna', text)
        self.assertIn('SOMBRA FICTICIA, Luz', text)
        self.assertIn('apellido materno Prueba, de estado civil soltera', text)
        self.assertIn('MUESTRA FICTICIA, Alba, D.N.I. N° FIC-002, CUIL N° FIC-C002, '
                      'apellido materno Ensayo, de estado civil soltera, y la Sra. SOMBRA FICTICIA, Luz', text)
        appe = ' '.join(self.paragraphs(folder, 'appe'))
        self.assertIn('Comparecen', appe)
        self.assertIn('SOMBRA FICTICIA, Luz', appe)

    def test_escrituracion_sin_pago_omits_payment_sentence(self):
        self.escrituracion_catalog()
        folder = self.output / 'revision-001'
        result = self.run_proof(flags=('--tramite', 'escrituracion', '--sin-pago'))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = ' '.join(self.paragraphs(folder, 'informe'))
        self.assertNotIn('cancelado el precio', text)
        self.assertIn('a favor de la Sra. ANTERIOR, Ficticia', text)

    def test_personas_plural_conflict_without_mutation(self):
        self.escrituracion_catalog()
        self.success(1)
        before = self.snapshot()
        result = self.run_proof(flags=('--plural', '--personas', '3'))
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stderr.endswith('--plural equivale a --personas 2; no los combines con otro valor\n'))
        self.assertEqual(self.snapshot(), before)

    def test_mixto_rejects_triple(self):
        self.escrituracion_catalog()
        result = self.run_proof(flags=('--genero', 'mixto', '--personas', '3'))
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stderr.endswith('--genero mixto requiere exactamente dos adjudicatarios\n'))

    def check_escrituracion_rerun(self):
        first = self.snapshot()
        self.assertEqual(len(first), 5)
        result = self.run_proof(flags=('--tramite', 'escrituracion', '--genero', 'masculino'))
        self.assertEqual(result.returncode, 0, result.stderr)
        second = self.snapshot()
        self.assertEqual(len(second), 9)
        self.assertTrue({path: second[path] for path in first} == first, 'first revision or history changed')
        return second

    def test_acta_list_and_template_revisions(self):
        self.success(1)
        second = self.check_unchanged_rerun()
        self.check_history()
        with ZipFile(self.output / 'acta_consejo.odt') as acta, ZipFile(self.models / 'acta_consejo.odt') as model:
            text = body(acta)
            self.assertTrue([ET.tostring(p) for p in text[:-2]] == [ET.tostring(p) for p in body(model)],
                            'acta template body changed')
            acta_list, label = text[-2:]
            self.assertEqual((acta_list.tag, label.tag, label.text, len(label)), (TEXT + 'list', TEXT + 'p', LABEL, 0))
            self.assertEqual([p.tag for p in acta_list.iter()],
                             [TEXT + tag for tag in ('list', 'list-item', 'p', 'span', 'tab')])
            entry = acta_list[0][0]
            self.assertTrue(not entry.text and entry[0].text == 'Expte:' and not entry[0].tail and not entry[1].text,
                            'expected Expte immediately followed by a single tab')
            styles = ET.fromstring(acta.read('content.xml')).find('office:automatic-styles', NS)
            list_style = acta_list.get(TEXT + 'style-name')
            style = styles.find(f'text:list-style[@style:name="{list_style}"]/text:list-level-style-number', NS)
            self.assertIsNotNone(style, 'missing numbered acta list style')
            self.assertEqual(style.get(f'{{{NS["style"]}}}num-format'), '1', 'acta list is not numbered')
            tail, offset = entry[1].tail or '', 0
            for check, segment in (
                ('case header', f'{CASE} (NI): '),
                ('purpose', 'Por el que se pretende la Regularización Dominial del inmueble identificado como '),
                ('lot and block', 'lote Nº DEMO-999 de la manzana Nº FICCIÓN, '),
                ('neighborhood', 'de la vecinal denominada “Barrio Imaginario” de esta ciudad, '),
                ('survey', 'con las medidas, superficie y linderos que surgen del plano de mensura ficticia '
                           'Nº PL-FIC-000, '),
                ('recommendation', 'en el que se aconseja adjudicar dicho inmueble a favor de su actual ocupante, '
                                   'sra. Ejemplo Ficticia Luna, D.N.I. N° FIC-000, '),
                ('deed', 'para así, una vez cancelado el precio de venta, proceder al otorgamiento de la Escritura '
                         'Pública traslativa de dominio, '),
                ('ordinance', 'con el fin de poder dar continuidad al Programa de Regularización Dominial enmarcado '
                              'en la Ordenanza Nº 11.631'),
                ('ending', '.-'),
            ):
                end = offset + len(segment)
                with self.subTest(check=check):
                    self.assertTrue(tail[offset:end] == segment, 'acta segment differs')
                offset = end
            self.assertTrue(len(tail) == offset, 'unexpected acta entry length')

        self.template('resolucion', year=2027)  # Edit the .local copy in the template folder.
        third = self.success(3)
        revised = self.snapshot()
        self.assertEqual(len(revised), 17)
        self.assertTrue(all(revised[path] == raw for path, raw in second.items() if path != 'historial.json'),
                        'previous drafts or the single acta changed')
        self.assertNotEqual(revised['historial.json'], second['historial.json'])
        self.check_history()
        with ZipFile(third / 'resolucion.odt') as draft, ZipFile(self.models / 'resolucion.odt') as model:
            raw = draft.read('styles.xml')
            self.assertTrue(raw == model.read('styles.xml'), 'edited header not preserved')
            legend = ET.fromstring(raw).find('.//style:header', NS)[2]
            self.assertTrue(legend.text == '2027 | Santa Fe Ciudad', 'edited legend missing')

    def test_corrected_singular_honorifics(self):
        folder = self.success(1)
        self.assert_paragraph(folder, 'notificacion', f'Señora: {PERSON}', 'single honorific')
        self.assert_paragraph(folder, 'notificacion', 'Se informa a Ud. que la beneficiaria ocupa el lote y queda notificada.-', 'singular notification')

    def test_form_person_markers_exclude_domicile(self):
        folder = self.success(1)
        for kind, expected in (
            ('appe', f'Comparece {DETAILS}, de acuerdo al expediente.'),
            ('notificacion', f'Adjudicar a favor de {DETAILS}, el inmueble.'),
            ('informe', f'Adjudicar a favor de {DETAILS}, según el informe.'),
            ('resolucion', f'Adjudicar a favor de {DETAILS}, el inmueble.'),
        ):
            self.assert_paragraph(folder, kind, expected, 'form fields and punctuation')

    def test_all_variants_exclude_domicile_in_both_odt_parts(self):
        leaks = set()
        for number, flags in enumerate(product(((), ('--sin-croquis',)), ((), ('--sin-conformidad',)),
                                               ((), ('--genero', 'masculino')), ((), ('--plural',)))):
            self.output = self.root / f'variant-{number:02d}'
            folder = self.success(1, *(flag for group in flags for flag in group))
            for kind in ROLES:
                with ZipFile((self.output if kind == 'acta_consejo' else folder) / f'{kind}.odt') as doc:
                    for part in ('content.xml', 'styles.xml'):
                        raw = doc.read(part)
                        ps = (p for p in ET.fromstring(raw).iter() if p.tag in (TEXT + 'p', TEXT + 'h'))
                        if b'domicilio' in raw.lower() or any('domicilio' in ''.join(p.itertext()).casefold() for p in ps):
                            leaks.add((kind, part))
        self.assertEqual(sorted(leaks), [])

    def test_resolucion_label_does_not_add_a_list(self):
        for static in (False, True):
            with self.subTest(static=static):
                self.template('resolucion', static_list=static)
                self.output = self.root / f'list-{static}'
                folder = self.success(1)
                with ZipFile(folder / 'resolucion.odt') as doc, ZipFile(self.models / 'resolucion.odt') as model:
                    draft, original = body(doc), body(model)
                    start = next(i for i, p in enumerate(draft) if p.tag == TEXT + 'p' and p.text == 'Por ello:')
                    self.assertEqual([p.tag for p in draft[start - 1:start + 3 + static]],
                                     [TEXT + 'p'] * 2 + [TEXT + 'list'] * static + [TEXT + 'p'] * 2)
                    self.assertTrue(draft[start + 1 + static].text == 'Se resuelve:', 'resolutive text reordered')
                    self.assertEqual(len(list(draft.iter(TEXT + 'list'))), int(static))
                    if static:
                        self.assertTrue(ET.tostring(draft[start + 1]) == ET.tostring(original[start + 1]),
                                        'static list altered')
                    label = draft[-1]
                    self.assertEqual((label.tag, label.text, label.attrib, len(label)), (TEXT + 'p', LABEL, {}, 0))

    def test_appe_has_no_leading_number(self):
        folder = self.success(1)
        with ZipFile(folder / 'appe.odt') as doc, ZipFile(self.models / 'appe.odt') as model:
            source, draft = body(model), body(doc)
            self.assertEqual([p.tag for p in draft], [source[0].tag, *[p.tag for p in source[2:]], TEXT + 'p'])
            self.assertTrue(ET.tostring(draft[0]) == ET.tostring(source[0]), 'declarations changed')
            self.assertEqual((draft[1].text, draft[-1].text, len(draft[-1])), (f'{CASE} (NI)', LABEL, 0))
            self.assertTrue(''.join(draft[3].itertext()).startswith('Comparece '), 'template paragraphs reordered')

    def test_optional_blocks_omit_their_own_clause(self):
        croquis = ', y con croquis de relevamiento de la vivienda'
        kinds = ('informe', 'resolucion')
        default = self.success(1)
        originals = {kind: self.paragraphs(default, kind) for kind in kinds}
        for kind in kinds:
            self.assertEqual(sum(croquis in p for p in originals[kind]), 1)
            self.assertEqual(sum('su conformidad' in p for p in originals[kind]), 1)
        for flag in ('--sin-croquis', '--sin-conformidad'):
            with self.subTest(flag=flag):
                self.output = self.root / flag[2:]
                folder = self.success(1, flag)
                for kind in kinds:
                    clause = croquis + (' a fs. DEMO-14' if kind == 'informe' else '')
                    expected = ([p.replace(clause, '') for p in originals[kind]] if flag == '--sin-croquis' else
                                [p for p in originals[kind] if 'su conformidad' not in p])
                    self.assertTrue(self.paragraphs(folder, kind) == expected, f'{kind}: optional clause or neighbors changed')

    def test_de_el_contracts_across_gender_and_number(self):
        uncontracted = re.compile(r'\bde\s+el\b', re.I)
        for masculine, plural in product((False, True), repeat=2):
            flags = (('--genero', 'masculino') if masculine else ()) + (('--plural',) if plural else ())
            self.output = self.root / f'contraction-{int(masculine)}-{int(plural)}'
            folder = self.success(1, *flags)
            for kind in ROLES:
                with ZipFile((self.output if kind == 'acta_consejo' else folder) / f'{kind}.odt') as doc:
                    for part in ('content.xml', 'styles.xml'):
                        with self.subTest(flags=flags, kind=kind, part=part):
                            ps = (p for p in ET.fromstring(doc.read(part)).iter() if p.tag in (TEXT + 'p', TEXT + 'h'))
                            self.assertFalse(any(uncontracted.search(''.join(p.itertext())) for p in ps),
                                             'uncontracted masculine article')
            join = 'del Sr.' if masculine else 'de la Sra.'
            second = ' y el Sr. ' if masculine else ' y la Sra. '
            for kind in ('informe', 'resolucion', 'notificacion'):
                ps = self.paragraphs(folder, kind)
                with self.subTest(flags=flags, kind=kind, paragraph='award'):
                    self.assertEqual(sum(p.startswith(f'Adjudicar a favor {join} ') for p in ps), 1)
                if kind != 'notificacion':
                    with self.subTest(flags=flags, kind=kind, paragraph='conformity'):
                        self.assertEqual(sum('su conformidad' in p and f'a favor {join} ' in p
                                             and (second in p) == plural for p in ps), 1)

    def test_person_agreement_variants(self):
        for flags, title, names, sa, n, s, full, acta in (
            (('--genero', 'masculino'), 'Señor', 'EJEMPLO FICTICIO, Sol', 'o', '', '',
             'el Sr. EJEMPLO FICTICIO, Sol, D.N.I. N° FIC-000, CUIL N° FIC-C000, apellido materno Modelo, de estado civil soltero',
             'su actual ocupante, sr. Ejemplo Ficticio Sol, D.N.I. N° FIC-000'),
            (('--plural',), 'Señoras', 'EJEMPLO FICTICIA, Luna y MUESTRA FICTICIA, Alba', 'a', 'n', 's',
             f'{DETAILS}, y la Sra. MUESTRA FICTICIA, Alba, D.N.I. N° FIC-002, CUIL N° FIC-C002, apellido materno Ensayo, de estado civil soltera',
             'sus actuales ocupantes, la Sra. EJEMPLO FICTICIA, Luna, D.N.I. N° FIC-000, y '
             'la Sra. MUESTRA FICTICIA, Alba, D.N.I. N° FIC-002'),
            (('--genero', 'masculino', '--plural'), 'Señores', 'EJEMPLO FICTICIO, Sol y MUESTRA FICTICIO, Río', 'o', 'n', 's',
             'el Sr. EJEMPLO FICTICIO, Sol, D.N.I. N° FIC-000, CUIL N° FIC-C000, apellido materno Modelo, de estado civil soltero, y '
             'el Sr. MUESTRA FICTICIO, Río, D.N.I. N° FIC-002, CUIL N° FIC-C002, apellido materno Ensayo, de estado civil soltero',
             'sus actuales ocupantes, el Sr. EJEMPLO FICTICIO, Sol, D.N.I. N° FIC-000, y '
             'el Sr. MUESTRA FICTICIO, Río, D.N.I. N° FIC-002'),
        ):
            with self.subTest(flags=flags):
                self.output = self.root / '-'.join(flag.lstrip('-') for flag in flags)
                folder = self.success(1, *flags)
                article = ('los' if sa == 'o' else 'las') if s else 'el'
                indirect = 'al' if article == 'el' else f'a {article}'
                self.assert_paragraph(folder, 'notificacion', f'{title}: {names}', 'honorific and names')
                self.assert_paragraph(folder, 'notificacion', f'Se informa a Ud{s}. que {article} beneficiari{sa}{s} '
                                      f'ocupa{n} el lote y queda{n} notificad{sa}{s}.-', 'person and verb agreement')
                self.assert_paragraph(folder, 'resolucion', f'Se dispone que {article} adjudicatari{sa}{s} '
                                      f'quede{n} notificad{sa}{s}.', 'adjudicatario agreement')
                for kind in ('notificacion', 'resolucion'):
                    self.assert_paragraph(folder, kind, f'Hágase saber {indirect} adjudicatari{sa}{s}.', 'contracted article')
                self.assert_paragraph(folder, 'appe', f'Comparece{n} {full}, de acuerdo al expediente.', 'person joins')
                if s:
                    joined = f'del {full[3:]}' if sa == 'o' else f'de {full}'
                    for kind, end in (('informe', 'según el informe.'), ('resolucion', 'el inmueble.'),
                                      ('notificacion', 'el inmueble.')):
                        self.assert_paragraph(folder, kind, f'Adjudicar a favor {joined}, {end}', 'person joins')
                self.check_unchanged_rerun(*flags)
                self.check_history()
                for kind in ROLES:
                    with self.subTest(kind=kind), ZipFile((self.output if kind == 'acta_consejo' else folder) / f'{kind}.odt') as doc:
                        for part in ('content.xml', 'styles.xml'):
                            text = ''.join(ET.fromstring(doc.read(part)).itertext())
                            self.assertFalse(re.search(r'\{[A-Za-z][A-Za-z0-9_-]*\}', text), 'unresolved marker')
                        if kind == 'acta_consejo':
                            draft = body(doc)
                            entry, label = draft[-2:]
                            self.assertEqual((entry.tag, len(entry), label.tag, len(label)), (TEXT + 'list', 1, TEXT + 'p', 0))
                            self.assertEqual(len(list(draft.iter(TEXT + 'list'))), 1)
                            self.assertTrue(label.text == LABEL and sum(p.text == LABEL for p in draft) == 1,
                                            'expected exactly one acta label')
                            self.assertTrue(f'a favor de {acta}, para así' in ''.join(entry.itertext()), 'acta agreement')

    def test_corrected_model_joins(self):
        folder = self.success(1)
        for kind, evidence, antecedent, social in (
            ('informe', ' de fs. DEMO-12, y demás documentación adjunta a fs. DEMO-13,',
             'al lote en cuestión (vid. fs. DEMO-03)',
             'a fs. DEMO-11, se agrega informe social de los ocupantes, con planilla de datos a fs. DEMO-10, '
             'y con croquis de relevamiento de la vivienda a fs. DEMO-14.-'),
            ('resolucion', ', y demás documentación adjunta,', 'del lote en cuestión',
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

    def test_letterhead_and_split_runs_preserved_in_odt(self):
        folder = self.success(1)
        for kind in ROLES:
            with self.subTest(role=kind), ZipFile((self.output if kind == 'acta_consejo' else folder) / f'{kind}.odt') as draft, \
                    ZipFile(self.models / f'{kind}.odt') as model:
                self.assertEqual(draft.namelist(), model.namelist())
                first = draft.infolist()[0]
                self.assertEqual((first.filename, first.compress_type, draft.read(first)), ('mimetype', ZIP_STORED, MIME.encode()))
                target = body(draft)
                self.assertEqual((target[-1].tag, target[-1].text, len(target[-1])), (TEXT + 'p', LABEL, 0))
                original = body(model)
                unchanged = set(model.namelist()) - {'content.xml'}
                if kind in ('informe', 'notificacion', 'appe'):
                    unchanged.remove('styles.xml')
                    styles = ET.fromstring(model.read('styles.xml'))
                    header, footer = styles.find('.//style:master-page', NS)
                    header[0].text, header[0][0].text, footer[0].text = f'{CASE} (NI)', None, f'{CASE} (NI)'
                    self.assertTrue(ET.tostring(ET.fromstring(draft.read('styles.xml'))) == ET.tostring(styles),
                                    'header/footer marker changed style or structure')
                for part in unchanged:
                    self.assertTrue(draft.read(part) == model.read(part), f'unmodified part changed: {part}')
                if kind == 'resolucion':
                    self.assertTrue(ET.tostring(target[0]) == ET.tostring(original[0]), 'resolution number changed')
                    expected = original[1]
                    expected[0][0].tail, expected[1].text = f'{CASE} (NI)', ' '
                    self.assertTrue(ET.tostring(target[1]) == ET.tostring(expected), 'case marker changed run structure')
                    self.assertEqual(len(target), len(original) + 1)
                if kind == 'informe':
                    table = 'table:table/table:table-row/table:table-cell/text:p'
                    expected = original.find(table, NS)
                    expected[0].text, expected[1].text = 'antes lote Nº DEMO-999 de la manzana Nº FICCIÓN', ' después '
                    self.assertTrue(ET.tostring(target.find(table, NS)) == ET.tostring(expected), 'split marker changed table or spacing')

    def assert_catalog_rejections(self, output):
        invalid_odt = 'paquete ODT ilegible o inválido; reabrí y guardá una copia .odt válida'
        for kind, check, message in (
            ('informe', 'missing', 'falta el archivo; revisá la ruta .local del catálogo'),
            ('informe', 'extension', 'extensión distinta de .odt; guardá la plantilla como .odt en Writer'),
            ('informe', 'docx', 'no se admite .docx; guardá la plantilla como .odt en Writer'),
            ('resolucion', 'macro', 'macros o scripts no permitidos; guardá una copia .odt sin macros ni scripts'),
            ('notificacion', 'external', 'relación externa no permitida; quitá el vínculo externo en Writer'),
            ('acta_consejo', 'unknown', 'marcador desconocido {NO_EXISTE}; restaurá el token exacto del modelo'),
            ('appe', 'unreadable', invalid_odt),
            ('appe', 'mime', invalid_odt),
            ('notificacion', 'domicile_body', 'domicilio no permitido en content.xml, párrafo 7; quitá la mención en Writer'),
            ('resolucion', 'domicile_header', 'domicilio no permitido en styles.xml, párrafo 4; quitá la mención en Writer'),
        ):
            with self.subTest(check=check):
                path = self.models / f'{kind}.odt'
                valid_template = path.read_bytes()
                valid_catalog = self.catalog.read_text()
                prior = self.snapshot()
                try:
                    if check in ('missing', 'extension', 'docx'):
                        name = 'ausente.odt' if check == 'missing' else f'{kind}.' + ('docx' if check == 'docx' else 'zip')
                        if check != 'missing':
                            (self.models / name).write_bytes(b'wrong-extension fixture')
                        self.catalog.write_text(valid_catalog.replace(path.name, name))
                    elif check == 'unreadable':
                        path.write_bytes(b'not an odt')
                    elif check == 'mime':
                        self.template(kind, mime='application/vnd.oasis.opendocument.spreadsheet')
                    elif check.startswith('domicile_'):
                        self.template(kind, domicile=check.split('_')[1])
                    else:
                        self.template(kind, **{check: True})
                    result = self.run_proof(output)
                    self.assertEqual(result.returncode, 1)
                    if output != self.output:
                        self.assertFalse(output.exists(), 'a rejected input created an output folder')
                    self.assertTrue(self.snapshot() == prior, 'a rejected input changed the previous outputs')
                    report = ''.join(f'error: {role}: {message}\n' if role == kind else f'ok: {role}\n' for role in ROLES)
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (1, '', report))
                finally:
                    self.catalog.write_text(valid_catalog)
                    path.write_bytes(valid_template)

    def test_invalid_inputs_do_not_create_output(self):
        self.assert_catalog_rejections(self.root / 'no-creada')

    def test_invalid_inputs_leave_outputs_and_revision_number_unchanged(self):
        self.success(1)
        self.assert_catalog_rejections(self.output)
        self.success(2)

    def test_unrelated_output_is_not_overwritten(self):
        self.success(1)
        (self.output / 'acta_consejo.odt').write_bytes(b'unrelated file')
        first = self.snapshot()
        result = self.run_proof()
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (1, '', 'error: la salida no es una carpeta de esta prueba\n'))
        self.assertEqual(self.snapshot(), first)


if __name__ == '__main__':
    unittest.main()
