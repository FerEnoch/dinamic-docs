"""Offline, synthetic structural proof for one Adjudicación case."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from stat import S_ISREG
import sys
from xml.dom import Node, minidom
from xml.parsers.expat import ExpatError
from zipfile import BadZipFile, ZipFile
from zlib import error as CompressionError

CASE = 'DEMO-ADJ-0001'
DRAFT = 'BORRADOR SINTÉTICO'
LABEL = f'{DRAFT} — {CASE}'
PERSON = 'Luna Ejemplo Ficticia'
TITLE = 'Sra.'
ADJ_NAME = f'la {TITLE} {PERSON}'
ADJ_ID = f'{ADJ_NAME}, D.N.I. N° FIC-000'
SIGNER = 'Eco Simulado, D.N.I. N° FIC-001'
RESIDENCE = 'quien también reside'
CONSENTS = 'manifiesta'
LOT = 'lote DEMO-999, manzana FICCIÓN'
KINDS = ('informe', 'resolucion', 'notificacion', 'appe')
ACTA = 'acta_consejo.docx'
HISTORY = 'historial.json'
CATALOG = Path(__file__).resolve().parents[1] / 'plantillas-piloto.json'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
XML = 'http://www.w3.org/XML/1998/namespace'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
OFFICE_DOCUMENT = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument'
MAIN = 'word/document.xml'
NUMBERING = 'word/numbering.xml'
DOCX_TYPE = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml'
STORY = re.compile(r'word/(?:document|header[0-9]+|footer[0-9]+|footnotes|endnotes)\.xml')
MARKER = re.compile(r'\{([A-Za-z][A-Za-z0-9_-]*)\}')
MACRO_ERROR = 'contenido habilitado para macros; guardá una copia .docx sin macros'
# The 48 pilot markers are explicit; clauses own the delimiters absent from the models.
VALUES = {
    'ACRED_POSESION_DOCUMENTACION': ' y demás documentación adjunta a fs. DEMO-13',
    'ACRED_POSESION_DOCUMENTACION_RESOL': ' y demás documentación adjunta',
    'ADJ_NyA': ADJ_NAME, 'ADJ_PERS': ADJ_ID,
    'ADJ_PERS_FINAL': f'{ADJ_ID}, con domicilio ficticio en Calle Imaginaria 000,',
    'ADJ_PERS_FINAL_APPE': f'{ADJ_ID}, con domicilio ficticio,',
    'AL_A-LA_ADJUD_GENERO': 'a la adjudicataria', 'AL_A_LA_ADJUD_GENERO': 'a la adjudicataria',
    'ANTEC_DOCS_FS': ' (vid. fs. DEMO-03)', 'ANTEC_FS': 'DEMO-02',
    'ANTEC_INFO': 'no se registran antecedentes de adjudicación',
    'ANT_CONSTATACION': ' mediante anterior constatación de fs. DEMO-12',
    'ANT_CONSTATACION_RESOL': ' mediante anterior constatación',
    'AVALUO_FISCAL': '$ 999 (simulado)', 'CARATULA_EXPTE': 'Expediente ficticio de Adjudicación',
    'CONFOR_FS': 'DEMO-04',
    'CONFOR_PFO_RESOL': (f'Que {SIGNER}, {RESIDENCE} en la vivienda en cuestión, {CONSENTS} su conformidad '
                        'respecto a la continuidad de los trámites tendientes a la Regularización Dominial del '
                        'inmueble, y al correspondiente otorgamiento de la Escritura Pública traslativa de '
                        f'dominio, a favor de {ADJ_NAME}.'),
    'CROQUIS': ', y con croquis de relevamiento de la vivienda a fs. DEMO-14',
    'CROQUIS_RESOL': ', y con croquis de relevamiento de la vivienda',
    # One adjudicataria, but the social report includes her household.
    'DEL_DE-LOS_OCUPANTE-S': 'de los ocupantes', 'DEL_DE_LOS_OCUPANTE_S': 'de los ocupantes',
    'DOMINIO': 'DOM-FIC-000', 'EL_LA_ADJUD_GENERO': 'la adjudicataria',
    'EL_LA_BENEF_GENERO': 'la beneficiaria', 'FECHA_CONSTATACION': '01/01/2099 (simulada)',
    'FIRMANTES': SIGNER, 'FS_CONSTATACION': 'DEMO-05', 'FS_DDJJ': 'DEMO-06',
    'FS_GEO_y_FS_SCIT': 'DEMO-07 y DEMO-08', 'FS_NEGCIT': 'DEMO-09', 'FS_PLANILLA_SOCIAL': 'DEMO-10',
    'GRUPO_FLIAR': ', quien reside junto a su grupo familiar ficticio', 'INFO_SOC': 'a fs. DEMO-11, ',
    'LOTE_MANZ': LOT, 'LOTE_MANZ_NOTIFICACION': 'lote DEMO-999 de la manzana FICCIÓN',
    'MANIFESTACION': CONSENTS, 'N': '', 'NUMERO_EXPTE': CASE,  # N/S: singular
    'O_A_ADJ_GENERO': 'notificada', 'PADRON_MUNIC': 'PAD-FIC-000', 'PARTIDA_INM': 'PART-FIC-000',
    'PLANO_NUM': 'PL-FIC-000', 'PLANO_OBJ': 'mensura ficticia', 'RESIDENCIA': RESIDENCE,
    'RESPONSABLE': 'Agente Ficción', 'S': '', 'SR_SRA_ADJ_GENERO': TITLE, 'VECINAL': 'Barrio Imaginario',
}

ACTA_ENTRY = (
    f'{CASE} — {VALUES["CARATULA_EXPTE"]}. Según el informe de regularización ficticio, {VALUES["ANTEC_INFO"]}. '
    f'Se pretende la Regularización Dominial del inmueble identificado como {LOT}, de la vecinal denominada '
    f'“{VALUES["VECINAL"]}”, con las medidas, superficie y linderos que surgen del plano de {VALUES["PLANO_OBJ"]} '
    f'Nº {VALUES["PLANO_NUM"]}; se aconseja adjudicar dicho inmueble a favor de su actual ocupante, {ADJ_ID}, '
    'para así, una vez cancelado el precio de venta, proceder al otorgamiento de la Escritura Pública '
    f'traslativa de dominio. ({DRAFT})'
)


class ProofError(Exception):
    pass


def parse_xml(raw):
    doc = minidom.parseString(raw)  # No package URI or external entity resolver is used.
    if doc.doctype is not None:
        raise ValueError('DTD')
    return doc


def elements(node):
    return (child for child in node.childNodes if child.nodeType == Node.ELEMENT_NODE)


def text_nodes(node):
    for child in elements(node):
        tag = child.localName if child.namespaceURI == W else None
        if tag == 't':
            yield child
        elif tag in {'p', 'tab', 'br', 'cr', 'drawing', 'pict', 'object', 'sym', 'fldChar',
                     'instrText', 'delText', 'noBreakHyphen', 'softHyphen'}:
            yield None  # Do not join text across an inline control or nested paragraph.
        else:
            yield from text_nodes(child)


def replace_markers(doc, values):
    changed = False
    for paragraph in doc.getElementsByTagNameNS(W, 'p'):
        nodes = list(text_nodes(paragraph))
        original = [''.join(c.data for c in n.childNodes if c.nodeType in (Node.TEXT_NODE, Node.CDATA_SECTION_NODE))
                    if n is not None else '\0' for n in nodes]
        texts = original.copy()
        spans, offset = [], 0
        for text in original:
            spans.append((offset, offset + len(text)))
            offset += len(text)
        # Work right-to-left so original offsets stay valid for earlier markers.
        for match in reversed(list(MARKER.finditer(''.join(original)))):
            key = match[1]
            if key not in values:
                raise ProofError(f'marcador desconocido {match[0]}; restaurá el token exacto del modelo')
            for i, (start, end) in enumerate(spans):
                if start < end and start < match.end() and end > match.start():
                    value = values[key] if start <= match.start() else ''
                    texts[i] = texts[i][:max(0, match.start() - start)] + value + texts[i][match.end() - start:]
        for node, old, new in zip(nodes, original, texts):
            if old == new:
                continue
            for child in list(node.childNodes):
                if child.nodeType in (Node.TEXT_NODE, Node.CDATA_SECTION_NODE):
                    node.removeChild(child)
            node.appendChild(doc.createTextNode(new))
            if new != new.strip():
                node.setAttributeNS(XML, 'xml:space', 'preserve')
            changed = True
    return changed


def add_paragraph(doc, body, before, content, *, acta=False):
    lead = ('<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'
            '<w:jc w:val="both"/></w:pPr><w:r><w:rPr><w:b/></w:rPr><w:t>Expte:</w:t><w:tab/></w:r>') if acta else ''
    node = parse_xml(f'<w:p xmlns:w="{W}">{lead}<w:r><w:t/></w:r></w:p>').documentElement
    paragraph = doc.importNode(node, True)
    paragraph.getElementsByTagNameNS(W, 't')[-1].appendChild(doc.createTextNode(content))
    body.insertBefore(paragraph, before)


def define_acta_list(raw):
    # The acta pilot already links an empty numbering part; only that draft needs a list definition.
    doc = parse_xml(raw)
    root = doc.documentElement
    if (root.namespaceURI, root.localName) != (W, 'numbering') or next(elements(root), None) is not None:
        raise ValueError('acta numbering')
    definitions = parse_xml(
        f'<w:numbering xmlns:w="{W}"><w:abstractNum xmlns:w="{W}" w:abstractNumId="0">'
        '<w:lvl w:ilvl="0"><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/>'
        '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
        f'<w:num xmlns:w="{W}" w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>'
    ).documentElement
    for node in elements(definitions):
        root.appendChild(doc.importNode(node, True))
    return doc.toxml(encoding='UTF-8')


def validate_package(source):
    names = source.namelist()
    types = parse_xml(source.read('[Content_Types].xml')).documentElement
    overrides = {el.getAttribute('PartName'): el.getAttribute('ContentType') for el in elements(types)}
    if (any('vba' in name.lower() for name in names)
            or any(re.search('vba|macroenabled', el.getAttribute('ContentType'), re.I) for el in elements(types))):
        raise ProofError(MACRO_ERROR)
    if (len(names) != len(set(names)) or types.namespaceURI != CT or types.localName != 'Types'
            or overrides.get('/' + MAIN) != DOCX_TYPE):
        raise ValueError('content types')
    main_targets = []
    for name in names:
        if not name.endswith('.rels'):
            continue
        root = parse_xml(source.read(name)).documentElement
        if root.namespaceURI != REL or root.localName != 'Relationships':
            raise ValueError('relationships')
        for relation in elements(root):
            kind, target = relation.getAttribute('Type'), relation.getAttribute('Target')
            if relation.getAttribute('TargetMode').strip().lower() == 'external' or re.match(r'//|[\w+.-]+:', target.strip()):
                raise ProofError('relación externa no permitida; quitá el vínculo externo en Writer')
            if 'vba' in kind.lower():
                raise ProofError(MACRO_ERROR)
            if name == '_rels/.rels' and kind == OFFICE_DOCUMENT:
                main_targets.append(target.lstrip('/'))
    if main_targets != [MAIN]:
        raise ValueError('document relationship')


def render(path, kind):
    try:
        if path.suffix.lower() != '.docx':
            raise ProofError('extensión distinta de .docx; guardá la plantilla como .docx en Writer')
        if not S_ISREG(path.stat().st_mode):
            raise ValueError('not a regular file')
        template_bytes = path.read_bytes()
        buffer = BytesIO()
        acta = kind == 'acta_consejo'
        # The notification has its own separate title marker before the bare name.
        values = dict(VALUES, ADJ_NyA=PERSON) if kind == 'notificacion' else VALUES
        with ZipFile(BytesIO(template_bytes)) as source, ZipFile(buffer, 'w') as draft:
            validate_package(source)
            if acta and NUMBERING not in source.namelist():
                raise ValueError('missing acta numbering')
            draft.comment = source.comment
            for member in source.infolist():
                raw = source.read(member)
                if acta and member.filename == NUMBERING:
                    raw = define_acta_list(raw)
                elif STORY.fullmatch(member.filename):
                    doc = parse_xml(raw)
                    changed = replace_markers(doc, values)
                    if member.filename == MAIN:
                        root = doc.documentElement
                        bodies = [el for el in elements(root) if (el.namespaceURI, el.localName) == (W, 'body')]
                        if (root.namespaceURI, root.localName) != (W, 'document') or len(bodies) != 1:
                            raise ValueError('document body')
                        body = bodies[0]
                        if acta or kind == 'resolucion':
                            end = next((el for el in elements(body) if (el.namespaceURI, el.localName) == (W, 'sectPr')), None)
                            add_paragraph(doc, body, end, ACTA_ENTRY if acta else LABEL, acta=acta)
                        else:
                            add_paragraph(doc, body, body.firstChild, LABEL)
                        changed = True
                    if changed:
                        raw = doc.toxml(encoding='UTF-8')  # Retains prefixes and in-scope xmlns declarations.
                draft.writestr(member, raw)
            if MAIN not in source.namelist():
                raise ValueError('missing main part')
        return template_bytes, buffer.getvalue()
    except FileNotFoundError:
        raise ProofError('falta el archivo; revisá la ruta .local del catálogo') from None
    except (OSError, BadZipFile, CompressionError, EOFError, ExpatError, KeyError, RuntimeError, ValueError):
        raise ProofError('paquete DOCX ilegible o inválido; reabrí y guardá una copia .docx válida') from None


def templates(catalog):
    try:
        data = json.loads(catalog.read_text(encoding='UTF-8'))
        entries = {kind: data['adjudicacion'][kind] for kind in KINDS}
        entries['acta_consejo'] = data['acta_consejo']
        return {kind: catalog.parent / entry['local'] for kind, entry in entries.items()}
    except (OSError, KeyError, TypeError, ValueError):
        raise ProofError('catálogo local inválido; se requieren cinco rutas .local') from None


def prepare_templates(catalog):
    drafts, report = {}, []
    digest = sha256()
    for kind, path in sorted(templates(catalog).items()):
        try:
            template_bytes, draft = render(path, kind)
        except ProofError as error:
            report.append(f'error: {kind}: {error}')
        else:
            drafts[f'{kind}.docx'] = draft
            digest.update(template_bytes)
            report.append(f'ok: {kind}')
    return drafts, digest.hexdigest(), report


def history_record(plantillas, acta):
    # The acta checksum lets us verify the previous singleton before refreshing it.
    record = {CASE: {'estado': DRAFT, 'plantillas': plantillas, 'acta': sha256(acta).hexdigest()}}
    return (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()


def revision_name(number):
    return f'revision-{number:03d}'


def next_revision(output, acta, drafts, plantillas):
    invalid = ProofError('la salida no es una carpeta de esta prueba')
    if output.is_symlink() or (output.exists() and not output.is_dir()):
        raise invalid
    entries = {p.name for p in output.iterdir()} if output.exists() else set()
    if not entries:
        return 1, None, None
    revisions = {revision_name(n) for n in range(1, len(entries) - 1)}
    if not revisions or entries != revisions | {ACTA, HISTORY}:
        raise invalid
    for name in (HISTORY, ACTA):
        path = output / name
        if path.is_symlink() or not path.is_file():
            raise invalid
    old_history = (output / HISTORY).read_bytes()
    try:
        old_revision = json.loads(old_history)[CASE]['plantillas']
        if not re.fullmatch('[0-9a-f]{64}', old_revision):
            raise ValueError('template hash')
    except (KeyError, TypeError, ValueError):
        raise invalid from None
    old_acta = (output / ACTA).read_bytes()
    if (old_history != history_record(old_revision, old_acta)
            or (old_revision == plantillas and old_acta != acta)):
        raise invalid
    for name in revisions:
        path = output / name
        if path.is_symlink() or not path.is_dir() or {p.name for p in path.iterdir()} != drafts.keys():
            raise invalid
        if any(p.is_symlink() or not p.is_file() for p in path.iterdir()):
            raise invalid
    return len(revisions) + 1, old_acta, old_history


def main():
    parser = argparse.ArgumentParser(description='Prueba estructural local de Adjudicación con datos ficticios.')
    parser.add_argument('--output', required=True, type=Path, help='Carpeta descartable: nueva, vacía o de esta prueba.')
    parser.add_argument('--catalog', default=CATALOG, type=Path,
                        help='Catálogo de cinco .docx locales editables; por defecto plantillas-piloto.json en la raíz.')
    args = parser.parse_args()
    output = args.output.absolute()
    try:
        drafts, plantillas, report = prepare_templates(args.catalog)
        if len(drafts) != len(report):
            print(*report, sep='\n', file=sys.stderr)
            return 1
        acta = drafts.pop(ACTA)
        number, old_acta, old_history = next_revision(output, acta, drafts, plantillas)
        print(*report, sep='\n')
        folder = output / revision_name(number)
        output.mkdir(exist_ok=True)
        folder.mkdir()
        for name, raw in drafts.items():
            with (folder / name).open('xb') as file:
                file.write(raw)
        for name, old, raw in ((ACTA, old_acta, acta), (HISTORY, old_history, history_record(plantillas, acta))):
            if old != raw:
                with (output / name).open('xb' if old is None else 'wb') as file:
                    file.write(raw)
    except (ProofError, OSError) as error:
        print(f'error: {error if isinstance(error, ProofError) else "no se pudo usar la carpeta de salida"}', file=sys.stderr)
        return 1
    print(f'{DRAFT} | {CASE}\nRevisión: {folder}\nActa: {output / ACTA}\nHistorial: {output / HISTORY}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
