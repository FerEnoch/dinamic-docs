"""Offline, synthetic structural proof for one Adjudicación case."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from xml.dom import Node, minidom
from xml.parsers.expat import ExpatError
from zipfile import BadZipFile, ZipFile
from zlib import error as CompressionError

CASE = 'DEMO-ADJ-0001'
DRAFT = 'BORRADOR SINTÉTICO'
LABEL = f'{DRAFT} — {CASE}'
PERSON = 'Luna Ejemplo Ficticia'
LOT = 'lote DEMO-999, manzana FICCIÓN'
KINDS = ('informe', 'resolucion', 'notificacion', 'appe')
ACTA = 'acta_consejo.docx'
HISTORY = 'historial.json'
RECORD = (json.dumps({CASE: {'estado': DRAFT}}, ensure_ascii=False, indent=2) + '\n').encode()
CATALOG = Path(__file__).resolve().parents[1] / 'plantillas-piloto.json'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
XML = 'http://www.w3.org/XML/1998/namespace'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
OFFICE_DOCUMENT = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument'
MAIN = 'word/document.xml'
DOCX_TYPE = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml'
STORY = re.compile(r'word/(?:document|header[0-9]+|footer[0-9]+|footnotes|endnotes)\.xml')
MARKER = re.compile(r'\{([A-Za-z][A-Za-z0-9_-]*)\}')
VALUES = {
    'ACRED_POSESION_DOCUMENTACION': 'Se adjunta constancia ficticia.',
    'ACRED_POSESION_DOCUMENTACION_RESOL': 'Que consta la documentación ficticia.',
    'ADJ_NyA': PERSON, 'ADJ_PERS': f'{PERSON}, documento FIC-000',
    'ADJ_PERS_FINAL': f'{PERSON}, documento FIC-000, con domicilio ficticio en Calle Imaginaria 000',
    'ADJ_PERS_FINAL_APPE': f'{PERSON}, documento FIC-000, domicilio ficticio',
    'AL_A-LA_ADJUD_GENERO': 'a la adjudicataria', 'AL_A_LA_ADJUD_GENERO': 'a la adjudicataria',
    'ANTEC_DOCS_FS': 'a fs. DEMO-03', 'ANTEC_FS': 'DEMO-02',
    'ANTEC_INFO': 'Informe de antecedentes ficticio.',
    'ANT_CONSTATACION': 'Constatación simulada en el inmueble.',
    'ANT_CONSTATACION_RESOL': 'Que se realizó una constatación simulada.',
    'AVALUO_FISCAL': '$ 999 (simulado)', 'CARATULA_EXPTE': 'Expediente ficticio de Adjudicación',
    'CONFOR_FS': 'DEMO-04',
    'CONFOR_PFO_RESOL': f'Que Eco Simulado, residente ficticio, manifestó su conformidad a favor de {PERSON}.',
    'CROQUIS': 'Se incorpora un croquis ficticio.', 'CROQUIS_RESOL': 'Que se adjuntó un croquis ficticio.',
    'DEL_DE-LOS_OCUPANTE-S': 'de la ocupante', 'DEL_DE_LOS_OCUPANTE_S': 'de la ocupante',
    'DOMINIO': 'DOM-FIC-000', 'EL_LA_ADJUD_GENERO': 'la adjudicataria',
    'EL_LA_BENEF_GENERO': 'la beneficiaria', 'FECHA_CONSTATACION': '01/01/2099 (simulada)',
    'FIRMANTES': 'Eco Simulado', 'FS_CONSTATACION': 'DEMO-05', 'FS_DDJJ': 'DEMO-06',
    'FS_GEO_y_FS_SCIT': 'DEMO-07 y DEMO-08', 'FS_NEGCIT': 'DEMO-09', 'FS_PLANILLA_SOCIAL': 'DEMO-10',
    'GRUPO_FLIAR': ', quien reside junto a su grupo familiar ficticio', 'INFO_SOC': 'a fs. DEMO-11, ',
    'LOTE_MANZ': LOT, 'LOTE_MANZ_NOTIFICACION': 'lote DEMO-999 de la manzana FICCIÓN',
    'MANIFESTACION': 'manifestó', 'N': '', 'NUMERO_EXPTE': CASE,  # N/S: singular
    'O_A_ADJ_GENERO': 'notificada', 'PADRON_MUNIC': 'PAD-FIC-000', 'PARTIDA_INM': 'PART-FIC-000',
    'PLANO_NUM': 'PL-FIC-000', 'PLANO_OBJ': 'mensura ficticia', 'RESIDENCIA': 'residente',
    'RESPONSABLE': 'Agente Ficción', 'S': '', 'SR_SRA_ADJ_GENERO': 'Señora', 'VECINAL': 'Barrio Imaginario',
}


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


def replace_markers(doc):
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
            if key not in VALUES:
                raise ProofError(f'marcador sin valor sintético: {match[0]}')
            for i, (start, end) in enumerate(spans):
                if start < end and start < match.end() and end > match.start():
                    value = VALUES[key] if start <= match.start() else ''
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


def add_paragraph(doc, body, before, content):
    node = doc.createDocumentFragment()
    for tag in ('p', 'r', 't'):
        name = f'{body.prefix}:{tag}' if body.prefix else tag
        child = doc.createElementNS(W, name)
        node.appendChild(child)
        if tag == 'p':
            paragraph = child
        node = child
    node.appendChild(doc.createTextNode(content))
    body.insertBefore(paragraph, before)


def validate_package(source):
    names = source.namelist()
    types = parse_xml(source.read('[Content_Types].xml')).documentElement
    overrides = {el.getAttribute('PartName'): el.getAttribute('ContentType') for el in elements(types)}
    if (len(names) != len(set(names)) or types.namespaceURI != CT or types.localName != 'Types'
            or overrides.get('/' + MAIN) != DOCX_TYPE
            or any('vba' in name.lower() for name in names)
            or any(re.search('vba|macroenabled', el.getAttribute('ContentType'), re.I) for el in elements(types))):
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
            if relation.getAttribute('TargetMode').lower() == 'external' or re.match(r'//|[\w+.-]+:', target):
                raise ProofError('relaciones externas no permitidas')
            if 'vba' in kind.lower():
                raise ValueError('macro relationship')
            if name == '_rels/.rels' and kind == OFFICE_DOCUMENT:
                main_targets.append(target.lstrip('/'))
    if main_targets != [MAIN]:
        raise ValueError('document relationship')


def render(path, kind):
    try:
        if path.suffix.lower() != '.docx':
            raise ValueError('extension')
        buffer = BytesIO()
        with ZipFile(path) as source, ZipFile(buffer, 'w') as draft:
            validate_package(source)
            draft.comment = source.comment
            for member in source.infolist():
                raw = source.read(member)
                if STORY.fullmatch(member.filename):
                    doc = parse_xml(raw)
                    changed = replace_markers(doc)
                    if member.filename == MAIN:
                        root = doc.documentElement
                        bodies = [el for el in elements(root) if (el.namespaceURI, el.localName) == (W, 'body')]
                        if (root.namespaceURI, root.localName) != (W, 'document') or len(bodies) != 1:
                            raise ValueError('document body')
                        body = bodies[0]
                        if kind == 'acta_consejo':
                            end = next((el for el in elements(body) if (el.namespaceURI, el.localName) == (W, 'sectPr')), None)
                            add_paragraph(doc, body, end, f'{LABEL} — {LOT}')
                        else:
                            add_paragraph(doc, body, body.firstChild, LABEL)
                        changed = True
                    if changed:
                        raw = doc.toxml(encoding='UTF-8')  # Retains prefixes and in-scope xmlns declarations.
                draft.writestr(member, raw)
            if MAIN not in source.namelist():
                raise ValueError('missing main part')
        return buffer.getvalue()
    except ProofError as error:
        raise ProofError(f'{kind}: {error}') from None
    except (OSError, BadZipFile, CompressionError, ExpatError, RuntimeError, ValueError):
        raise ProofError(f'{kind}: DOCX inválido o con macros') from None
    except KeyError:
        raise ProofError(f'{kind}: DOCX inválido o con macros') from None


def templates(catalog):
    try:
        data = json.loads(catalog.read_text(encoding='UTF-8'))
        entries = {kind: data['adjudicacion'][kind] for kind in KINDS}
        entries['acta_consejo'] = data['acta_consejo']
        return {kind: catalog.parent / entry['local'] for kind, entry in entries.items()}
    except (OSError, KeyError, TypeError, ValueError):
        raise ProofError('catálogo local inválido; se requieren cinco rutas .local') from None


def revision_name(number):
    return f'revision-{number:03d}'


def next_revision(output, acta, drafts):
    invalid = ProofError('la salida no es una carpeta de esta prueba')
    if output.is_symlink() or (output.exists() and not output.is_dir()):
        raise invalid
    entries = {p.name for p in output.iterdir()} if output.exists() else set()
    if not entries:
        return 1
    revisions = {revision_name(n) for n in range(1, len(entries) - 1)}
    if not revisions or entries != revisions | {ACTA, HISTORY}:
        raise invalid
    for name, content in ((ACTA, acta), (HISTORY, RECORD)):
        path = output / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != content:
            raise invalid
    for name in revisions:
        path = output / name
        if path.is_symlink() or not path.is_dir() or {p.name for p in path.iterdir()} != drafts.keys():
            raise invalid
        if any(p.is_symlink() or not p.is_file() for p in path.iterdir()):
            raise invalid
    return len(revisions) + 1


def main():
    parser = argparse.ArgumentParser(description='Prueba estructural local de Adjudicación con datos ficticios.')
    parser.add_argument('--output', required=True, type=Path, help='Carpeta descartable: nueva, vacía o de esta prueba.')
    parser.add_argument('--catalog', default=CATALOG, type=Path, help='Catálogo .local; por defecto plantillas-piloto.json en la raíz.')
    args = parser.parse_args()
    output = args.output.absolute()
    try:
        drafts = {f'{kind}.docx': render(path, kind) for kind, path in templates(args.catalog).items()}
        acta = drafts.pop(ACTA)
        number = next_revision(output, acta, drafts)
        folder = output / revision_name(number)
        output.mkdir(exist_ok=True)
        folder.mkdir()
        files = {folder / name: raw for name, raw in drafts.items()}
        if number == 1:
            files.update({output / ACTA: acta, output / HISTORY: RECORD})
        for path, raw in files.items():
            with path.open('xb') as file:
                file.write(raw)
    except (ProofError, OSError) as error:
        print(f'error: {error if isinstance(error, ProofError) else "no se pudo usar la carpeta de salida"}', file=sys.stderr)
        return 1
    print(f'{DRAFT} | {CASE}\nRevisión: {folder}\nActa: {output / ACTA}\nHistorial: {output / HISTORY}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
