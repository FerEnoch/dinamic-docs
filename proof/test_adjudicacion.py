from hashlib import sha256
import json
from pathlib import Path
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
DRAFT = 'BORRADOR SINTÉTICO'
LABEL = f'{DRAFT} — {CASE}'
MIME = 'application/vnd.oasis.opendocument.text'
NS = {p: f'urn:oasis:names:tc:opendocument:xmlns:{p}:1.0' for p in ('office', 'style', 'text', 'table', 'manifest')}
NS.update(xlink='http://www.w3.org/1999/xlink', fo='urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0')
XMLNS = ' '.join(f'xmlns:{p}="{uri}"' for p, uri in NS.items())
TEXT = f'{{{NS["text"]}}}'
TITLE = 'Sra.'
PERSON = 'Luna Ejemplo Ficticia'
IDENTITY = f'la {TITLE} {PERSON}, D.N.I. N° FIC-000'
SIGNER = 'Eco Simulado, D.N.I. N° FIC-001'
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

    def template(self, kind, *, macro=False, external=False, unknown=False, year=2026, mime=MIME):
        acta = kind == 'acta_consejo'
        letterhead = LETTERHEAD.replace('2026 |', f'{year} |')
        content = paragraph('{NUMERO_EXPTE}')
        if acta:
            content = '<text:sequence-decls/>' + paragraph('Acta base') + paragraph('Temario ficticio')
        elif kind == 'resolucion':
            content = paragraph('RESOLUCIÓN Nº<text:tab/>____') + RESOLUTION_CASE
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
        header = letterhead if kind == 'resolucion' else paragraph('' if acta else '{NUMERO_<text:span>EXPTE}</text:span>')
        footer = paragraph('{NO_<text:span>EXISTE}</text:span>' if unknown else
                           '{NUMERO_EXPTE}' if kind in ('informe', 'notificacion', 'appe') else 'Pie de prueba')
        if external:
            footer += paragraph('<text:a xlink:type="simple" xlink:href="https://example.invalid/">Vínculo</text:a>')
        files = {
            'content.xml': (f'<office:document-content {XMLNS} office:version="1.3">'
                            f'<office:body><office:text>{content}</office:text></office:body></office:document-content>'),
            'styles.xml': (f'<office:document-styles {XMLNS} office:version="1.3"><office:styles>'
                           '<style:style style:name="Bold" style:family="text"><style:text-properties fo:font-weight="bold"/></style:style>'
                           '<style:style style:name="Italic" style:family="text"><style:text-properties fo:font-style="italic"/></style:style>'
                           '<style:style style:name="Center" style:family="paragraph"><style:paragraph-properties fo:text-align="center"/></style:style>'
                           '</office:styles><office:automatic-styles><style:page-layout style:name="Page">'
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
            f'{report}{DRAFT} | {CASE}\nRevisión: {folder}\nActa: {self.output / "acta_consejo.odt"}\n'
            f'Historial: {self.output / "historial.json"}\n', ''))
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(f'{k}.odt' for k in KINDS))
        return folder

    def assert_paragraph(self, folder, kind, expected, label):
        with ZipFile(folder / f'{kind}.odt') as doc:
            paragraphs = [''.join(p.itertext()) for p in body(doc).findall('text:p', NS)]
        with self.subTest(kind=kind, paragraph=label):
            self.assertTrue(expected in paragraphs, 'missing expected paragraph')

    def check_history(self):
        templates = b''.join((self.models / f'{role}.odt').read_bytes() for role in ROLES)
        acta = (self.output / 'acta_consejo.odt').read_bytes()
        records = json.loads((self.output / 'historial.json').read_text(), object_pairs_hook=list)
        self.assertEqual([case for case, _ in records], [CASE])
        self.assertEqual(dict(records[0][1]), {
            'estado': DRAFT, 'plantillas': sha256(templates).hexdigest(), 'acta': sha256(acta).hexdigest(),
        })

    def test_acta_list_and_template_revisions(self):
        self.success(1)
        first = self.snapshot()
        self.assertEqual(len(first), 7)
        self.success(2)
        second = self.snapshot()
        self.assertEqual(len(second), 12)
        self.assertTrue({path: second[path] for path in first} == first, 'first revision, acta or history changed')
        for kind in KINDS:
            with self.subTest(role=kind):
                self.assertTrue(first[f'revision-001/{kind}.odt'] == second[f'revision-002/{kind}.odt'],
                                'repeated draft differs')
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
            style = styles.find(f'text:list-style[@style:name="{list_style}"]/text:list-level-style-bullet', NS)
            self.assertIsNotNone(style, 'missing acta list style')
            tail, offset = entry[1].tail or '', 0
            for check, segment in (
                ('case header', f'{CASE} (NI): '),
                ('purpose', 'Por el que se pretende la Regularización Dominial del inmueble identificado como '),
                ('lot and block', 'lote N° DEMO-999 de la manzana N° FICCIÓN, '),
                ('neighborhood', 'de la vecinal denominada “Barrio Imaginario” de esta ciudad, '),
                ('survey', 'con las medidas, superficie y linderos que surgen del plano de Mensura para '
                           'modificación de estado parcelario Nº PL-FIC-000, '),
                ('recommendation', 'en el que se aconseja adjudicar dicho inmueble a favor de su actual ocupante, '
                                   'la Sra. EJEMPLO FICTICIA, Luna, D.N.I. N° FIC-000, '),
                ('deed', 'para así, una vez cancelado el precio de venta, proceder al otorgamiento de la Escritura '
                         'Pública traslativa de dominio, '),
                ('ordinance', 'con el fin de poder dar continuidad al Programa de Regularización Dominial enmarcado '
                              'en la Ordenanza Nº FIC-99999'),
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
                    header[0].text, header[0][0].text, footer[0].text = CASE, None, CASE
                    self.assertTrue(ET.tostring(ET.fromstring(draft.read('styles.xml'))) == ET.tostring(styles),
                                    'header/footer marker changed style or structure')
                for part in unchanged:
                    self.assertTrue(draft.read(part) == model.read(part), f'unmodified part changed: {part}')
                if kind == 'resolucion':
                    self.assertTrue(ET.tostring(target[0]) == ET.tostring(original[0]), 'resolution number changed')
                    expected = original[1]
                    expected[0][0].tail, expected[1].text = CASE, ' '
                    self.assertTrue(ET.tostring(target[1]) == ET.tostring(expected), 'case marker changed run structure')
                    self.assertEqual(len(target), len(original) + 1)
                if kind == 'informe':
                    table = 'table:table/table:table-row/table:table-cell/text:p'
                    expected = original.find(table, NS)
                    expected[0].text, expected[1].text = 'antes lote DEMO-999, manzana FICCIÓN', ' después '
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
                    else:
                        self.template(kind, **{check: True})
                    result = self.run_proof(output)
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
