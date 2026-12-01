"""Offline, synthetic structural proof for one Adjudicación case."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
from stat import S_ISREG
import sys
from urllib.parse import unquote, urlsplit
from xml.dom import Node, minidom
from xml.parsers.expat import ExpatError
from zipfile import ZIP_STORED, BadZipFile, ZipFile
from zlib import error as CompressionError

CASE = 'DEMO-ADJ-0001'
ESC_CASE = 'DEMO-ESC-0001'
DRAFT = 'BORRADOR SINTÉTICO'
LABEL = f'{DRAFT} — {CASE}'
SIGNER = 'el Sr. SIMULADO, Eco, D.N.I. N° FIC-001'
RESIDENCE = 'quien también reside'
CONSENTS = 'manifiesta'
LOT_REF, BLOCK_REF = 'DEMO-999', 'FICCIÓN'
LOT = f'lote Nº {LOT_REF} de la manzana Nº {BLOCK_REF}'
KINDS = ('informe', 'resolucion', 'notificacion', 'appe')
ESC_KINDS = ('informe', 'resolucion', 'appe')
TRAMITE_CASES = {'adjudicacion': CASE, 'escrituracion': ESC_CASE}
TRAMITE_KINDS = {'adjudicacion': KINDS, 'escrituracion': ESC_KINDS}
ACTA = 'acta_consejo.odt'
HISTORY = 'historial.json'


def draft_label(case):
    return f'{DRAFT} — {case}'


def join_y(items):
    # Two people read «A y B»; three read «A, B y C», as in the approved references.
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return ' y '.join(items)
    return ', '.join(items[:-1]) + ' y ' + items[-1]


def join_comma_y(items):
    # Used where the approved wording keeps a comma before «y»: «A, y B» / «A, B, y C».
    if len(items) == 1:
        return items[0]
    return ', '.join(items[:-1]) + ', y ' + items[-1]
CATALOG = Path(__file__).resolve().parents[1] / 'plantillas-piloto.json'
ODF = 'urn:oasis:names:tc:opendocument:xmlns:'
OFFICE, TEXT, STYLE, SCRIPT, MANIFEST = (f'{ODF}{part}:1.0' for part in ('office', 'text', 'style', 'script', 'manifest'))
XLINK = 'http://www.w3.org/1999/xlink'
XML = 'http://www.w3.org/XML/1998/namespace'
MIMETYPE = 'application/vnd.oasis.opendocument.text'
MAIN = 'content.xml'
STYLES = 'styles.xml'
INDEX = 'META-INF/manifest.xml'
PART_ROOTS = {
    MAIN: (OFFICE, 'document-content'), STYLES: (OFFICE, 'document-styles'),
    'meta.xml': (OFFICE, 'document-meta'), INDEX: (MANIFEST, 'manifest'),
}
MARKER = re.compile(r'\{([A-Za-z][A-Za-z0-9_-]*)\}')
MACRO_PATH = re.compile(r'(?:^|/)(?:basic|scripts|dialogs)(?:/|$)', re.I)
MACRO_ERROR = 'macros o scripts no permitidos; guardá una copia .odt sin macros ni scripts'
LINK_ERROR = 'relación externa no permitida; quitá el vínculo externo en Writer'
def fixture(genero, count, sin_croquis, tramite, case, sin_pago=False):
    plural = count > 1
    masculino = genero in ('masculino', 'mixto')
    men = (('Sol', 'Ejemplo Ficticio', 'Modelo', True), ('Río', 'Muestra Ficticio', 'Ensayo', True),
           ('Cruz', 'Sombra Ficticia', 'Prueba', True))
    women = (('Luna', 'Ejemplo Ficticia', 'Modelo', False), ('Alba', 'Muestra Ficticia', 'Ensayo', False),
             ('Luz', 'Sombra Ficticia', 'Prueba', False))
    people = (men[0], women[1]) if genero == 'mixto' else men if masculino else women
    beneficiaries = people[:count]
    given_name, surname, *_ = beneficiaries[0]
    cover_names = '-'.join(person[1].upper() for person in beneficiaries) if plural else f'{surname.upper()} {given_name}'
    article, ending = ('el', 'o') if masculino else ('la', 'a')
    group = ('los' if masculino else 'las') if plural else article
    suffix = 's' if plural else ''
    indirect = 'al' if group == 'el' else f'a {group}'
    adjud = f'adjudicatari{ending}{suffix}'
    bare, names, identities, details, acta = [], [], [], [], []
    for (given, surname, maternal, person_masculine), number in zip(beneficiaries, ('000', '002', '004')):
        person_article, title, person_ending = ('el', 'Sr.', 'o') if person_masculine else ('la', 'Sra.', 'a')
        name = f'{surname.upper()}, {given}'
        titled = f'{person_article} {title} {name}'
        dni = f'D.N.I. N° FIC-{number}'
        identity = f'{titled}, {dni}'
        bare.append(name)
        names.append(titled)
        identities.append(identity)
        details.append(f'{identity}, CUIL N° FIC-C{number}, apellido materno {maternal}, de estado civil solter{person_ending}')
        if plural:
            acta.append(f'{person_article} {title} {surname.upper()}, {given}, {dni}')
        else:
            acta.append(f'{title.lower()} {surname} {given}, {dni}')
    adj_names = join_y(names)
    de_adj_names = f'del {adj_names[3:]}' if masculino else f'de {adj_names}'
    form = join_comma_y(details) + ','
    croquis = '' if sin_croquis else ', y con croquis de relevamiento de la vivienda'
    if tramite == 'escrituracion':
        # v1 prefixes the holder in Escrituración («del adjudicatario, ...»); APPE keeps the bare form.
        if plural:
            holder = 'de los adjudicatarios, ' if masculino else 'de las adjudicatarias, '
        else:
            holder = 'del adjudicatario, ' if masculino else 'de la adjudicataria, '
        final = holder + form
    else:
        final = form
    # The 48 pilot markers are explicit; clauses own the delimiters absent from the models.
    values = {
        'ACRED_POSESION_DOCUMENTACION': ', y demás documentación adjunta a fs. DEMO-13,',
        'ACRED_POSESION_DOCUMENTACION_RESOL': ', y demás documentación adjunta,',
        'ADJ_NyA': adj_names, 'ADJ_PERS': join_y(identities),
        'ADJ_PERS_FINAL': final, 'ADJ_PERS_FINAL_APPE': form,
        'AL_A-LA_ADJUD_GENERO': f'{indirect} {adjud}', 'AL_A_LA_ADJUD_GENERO': f'{indirect} {adjud}',
        'ANTEC_ANT_ADJ': 'la Sra. ANTERIOR, Ficticia, L.C. N° FIC-000',
        'ANTEC_DOCS_FS': ' (vid. fs. DEMO-03)', 'ANTEC_FS': 'DEMO-02',
        'ANTEC_INFO': ('no se registran antecedentes de adjudicación' if tramite == 'adjudicacion'
                       else 'se encuentra adjudicado por la Municipalidad de Santa Fe mediante resolución ficticia'),
        'ANT_CONSTATACION': ' mediante anterior constatación de fs. DEMO-12',
        'ANT_CONSTATACION_RESOL': ' mediante anterior constatación',
        'AVALUO_FISCAL': '$ 999 (simulado)',
        'CARATULA_EXPTE': (f'Regularización dominial Lote {LOT_REF}, Manzana {BLOCK_REF}-{cover_names}.-'
                           if tramite == 'adjudicacion'
                           else f'Regularización dominial Lote {LOT_REF}, Mz. {BLOCK_REF}.-'),
        'CONFOR_FS': 'DEMO-04',
        'CONFOR_PFO_RESOL': (f'Que {SIGNER}, {RESIDENCE} en la vivienda en cuestión, {CONSENTS} su conformidad '
                            'respecto a la continuidad de los trámites tendientes a la Regularización Dominial del '
                            'inmueble, y al correspondiente otorgamiento de la Escritura Pública traslativa de '
                            f'dominio, a favor {de_adj_names}.'),
        'CROQUIS': f'{croquis} a fs. DEMO-14' if croquis else '', 'CROQUIS_RESOL': croquis,
        # The social report still includes the household, irrespective of adjudicatario count/gender.
        'DEL_DE-LOS_OCUPANTE-S': 'de los ocupantes', 'DEL_DE_LOS_OCUPANTE_S': 'de los ocupantes',
        'DOMINIO': 'DOM-FIC-000', 'EL_LA_ADJUD_GENERO': f'{group} {adjud}',
        'EL_LA_BENEF_GENERO': f'{group} beneficiari{ending}{suffix}', 'FECHA_CONSTATACION': '01/01/2099 (simulada)',
        'FIRMANTES': SIGNER, 'FS_CONSTATACION': 'DEMO-05', 'FS_DDJJ': 'DEMO-06',
        'FS_GEO_y_FS_SCIT': 'DEMO-07 y DEMO-08', 'FS_NEGCIT': 'DEMO-09', 'FS_PLANILLA_SOCIAL': 'DEMO-10',
        'GRUPO_FLIAR': (', quienes residen' if plural else ', quien reside') + ' junto a su grupo familiar ficticio',
        'INFO_SOC': 'a fs. DEMO-11, ', 'LOTE_ANTERIOR': '', 'LOTE_MANZ': LOT, 'LOTE_MANZ_NOTIFICACION': LOT,
        'MANIFESTACION': CONSENTS, 'N': 'n' if plural else '', 'NUMERO_EXPTE': f'{case} (NI)',
        'O_A_ADJ_GENERO': f'notificad{ending}{suffix}', 'PADRON_MUNIC': 'PAD-FIC-000', 'PARTIDA_INM': 'PART-FIC-000',
        'PLANO_NUM': 'PL-FIC-000', 'PLANO_OBJ': 'mensura ficticia', 'RESIDENCIA': RESIDENCE,
        'RESPONSABLE': 'AF', 'S': suffix,
        'SIT_PAGO': ('' if sin_pago else '. Asimismo, comunica que se encuentra cancelado el precio de adjudicación'),
        'SR_SRA_ADJ_GENERO': ('Señores' if masculino else 'Señoras') if plural else ('Señor' if masculino else 'Señora'),
        'VECINAL': 'Barrio Imaginario',
    }
    # Mirror the supplied acta paragraph structure using only fictional case facts.
    occupants = 'sus actuales ocupantes' if plural else 'su actual ocupante'
    entry = (
        f'{case} (NI): Por el que se pretende la Regularización Dominial del inmueble identificado como '
        f'lote Nº {LOT_REF} de la manzana Nº {BLOCK_REF}, de la vecinal denominada “{values["VECINAL"]}” de esta ciudad, '
        f'con las medidas, superficie y linderos que surgen del plano de {values["PLANO_OBJ"]} '
        f'Nº {values["PLANO_NUM"]}, en el que se aconseja adjudicar dicho inmueble a favor de '
        f'{occupants}, {join_comma_y(acta)}, para así, una vez cancelado el precio '
        'de venta, proceder al otorgamiento de la Escritura Pública traslativa de dominio, con el fin de poder dar '
        'continuidad al Programa de Regularización Dominial enmarcado en la Ordenanza Nº 11.631.-'
    )
    return values, join_y(bare), entry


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
    for child in node.childNodes:
        if child.nodeType in (Node.TEXT_NODE, Node.CDATA_SECTION_NODE):
            yield child
        elif child.nodeType == Node.ELEMENT_NODE:
            if child.namespaceURI == TEXT and child.localName in ('span', 'a'):
                yield from text_nodes(child)
            else:
                yield None  # Spaces, tabs, breaks and nested blocks cannot join a marker.


def replace_markers(story, values, omit=None, *, contract_de_el=False):
    changed = False
    for paragraph in story.getElementsByTagNameNS(TEXT, 'p'):
        nodes = list(text_nodes(paragraph))
        original = [node.data if node is not None else '\0' for node in nodes]
        spans, offset = [], 0
        for text in original:
            spans.append((offset, offset + len(text)))
            offset += len(text)
        # Work right-to-left so original offsets stay valid for earlier markers.
        discard = False
        text = ''.join(original)
        for match in reversed(list(MARKER.finditer(text))):
            key = match[1]
            if key not in values:
                raise ProofError(f'marcador desconocido {match[0]}; restaurá el token exacto del modelo')
            discard |= key == omit
            begin, value = match.start(), values[key]
            if contract_de_el and value.startswith('el '):
                # v1 contracts «de el». Keep the marker's style even when «de » is in another run.
                prefix = re.search(r'\bde( +)$', text[:begin], re.I)
                if prefix:
                    begin, value = prefix.start(1), 'l' + value[2:]
            for node, (start, end) in zip(nodes, spans):
                if start < end and start < match.end() and end > begin:
                    replacement = value if start <= match.start() < end else ''
                    node.data = node.data[:max(0, begin - start)] + replacement + node.data[match.end() - start:]
            changed = True
        if discard:  # Validate all markers first, including those in an omitted paragraph.
            paragraph.parentNode.removeChild(paragraph)
    return changed


def remove_appe_leading_number(doc, body, styles):
    # The APPE model starts with one empty numbered list item after its sequence declarations.
    lead = next((el for el in elements(body) if (el.namespaceURI, el.localName) != (TEXT, 'sequence-decls')), None)
    if lead is None or (lead.namespaceURI, lead.localName) != (TEXT, 'list'):
        return
    items = list(elements(lead))
    if len(items) != 1 or (items[0].namespaceURI, items[0].localName) != (TEXT, 'list-item'):
        return
    paragraphs = list(elements(items[0]))
    if len(paragraphs) != 1 or (paragraphs[0].namespaceURI, paragraphs[0].localName) != (TEXT, 'p'):
        return
    if any(child.nodeType == Node.ELEMENT_NODE or getattr(child, 'data', '').strip() for child in paragraphs[0].childNodes):
        return
    style_name = lead.getAttributeNS(TEXT, 'style-name')
    if style_name and any(level.getAttributeNS(TEXT, 'level') == '1' and level.getAttributeNS(STYLE, 'num-format')
                          for part in (doc, styles) for style in part.getElementsByTagNameNS(TEXT, 'list-style')
                          if style.getAttributeNS(STYLE, 'name') == style_name
                          for level in style.getElementsByTagNameNS(TEXT, 'list-level-style-number')):
        body.removeChild(lead)


def fragment(doc, xml):
    return doc.importNode(parse_xml(xml).documentElement, True)


def append_acta(doc, body, styles, paragraph):
    root = doc.documentElement
    used = {el.getAttributeNS(STYLE, 'name') for part in (doc, styles) for el in part.getElementsByTagName('*')}
    prefix = 'ProofActa'
    while any(prefix + suffix in used for suffix in ('List', 'Entry', 'Lead')):
        prefix += '_'
    auto = next((el for el in elements(root) if (el.namespaceURI, el.localName) == (OFFICE, 'automatic-styles')), None)
    if auto is None:
        auto = root.insertBefore(fragment(doc, f'<office:automatic-styles xmlns:office="{OFFICE}"/>'), body.parentNode)
    numbered = next((style.getAttributeNS(STYLE, 'name') for part in (doc, styles)
                     for style in part.getElementsByTagNameNS(TEXT, 'list-style')
                     if style.getElementsByTagNameNS(TEXT, 'list-level-style-number')), None)
    list_style = '' if numbered else (
        f'<text:list-style style:name="{prefix}List"><text:list-level-style-number text:level="1" '
        'style:num-format="1" style:num-suffix="."><style:list-level-properties text:space-before="0.25in" '
        'text:min-label-width="0.25in"/></text:list-level-style-number></text:list-style>')
    if numbered is None:
        numbered = prefix + 'List'
    declaration = fragment(doc,
        f'<office:automatic-styles xmlns:office="{OFFICE}" xmlns:text="{TEXT}" xmlns:style="{STYLE}" '
        f'xmlns:fo="{ODF}xsl-fo-compatible:1.0">{list_style}'
        f'<style:style style:name="{prefix}Entry" style:family="paragraph">'
        '<style:paragraph-properties fo:text-align="justify"/></style:style>'
        f'<style:style style:name="{prefix}Lead" style:family="text">'
        '<style:text-properties fo:font-weight="bold"/></style:style></office:automatic-styles>')
    # Keep the prefix declarations on each added definition when moving them into the existing styles.
    for definition in list(elements(declaration)):
        for attr in ('xmlns:text', 'xmlns:style', 'xmlns:fo'):
            definition.setAttribute(attr, declaration.getAttribute(attr))
        auto.appendChild(definition)
    item = fragment(doc, f'<text:list-item xmlns:text="{TEXT}"><text:p text:style-name="{prefix}Entry">'
                         f'<text:span text:style-name="{prefix}Lead">Expte:</text:span><text:tab/></text:p>'
                         '</text:list-item>')
    item.getElementsByTagNameNS(TEXT, 'p')[0].appendChild(doc.createTextNode(paragraph))
    # Continue the template's numbered list instead of starting a second enumeration.
    previous = [el for el in elements(body) if (el.namespaceURI, el.localName) == (TEXT, 'list')
                and el.getAttributeNS(TEXT, 'style-name') == numbered]
    if previous:
        previous[-1].appendChild(item)
        return
    entry = fragment(doc, f'<text:list xmlns:text="{TEXT}" text:style-name="{numbered}"/>')
    entry.appendChild(item)
    body.appendChild(entry)


def validate_links(doc, name, parts):
    for el in doc.getElementsByTagName('*'):
        tag = (el.namespaceURI, el.localName)
        if (el.namespaceURI == SCRIPT or tag == (OFFICE, 'script')
                or (tag == (OFFICE, 'scripts') and any(c.nodeType == Node.ELEMENT_NODE
                    or (c.nodeType in (Node.TEXT_NODE, Node.CDATA_SECTION_NODE) and c.data.strip()) for c in el.childNodes))):
            raise ProofError(MACRO_ERROR)
        # Disallow explicit bases: a relative link must resolve inside this package.
        if el.getAttributeNS(XML, 'base').strip():
            raise ProofError(LINK_ERROR)
        href = urlsplit(el.getAttributeNS(XLINK, 'href').strip())
        if href.scheme in ('macro', 'vnd.sun.star.script'):
            raise ProofError(MACRO_ERROR)
        path = unquote(href.path)
        if href.scheme or href.netloc or path.startswith('/') or '\\' in path:
            raise ProofError(LINK_ERROR)
        if path:
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
            if target != '.' and target not in parts and not any(p.startswith(target + '/') for p in parts):
                raise ProofError(LINK_ERROR)


def paragraph_text(node):
    for child in node.childNodes:
        if child.nodeType in (Node.TEXT_NODE, Node.CDATA_SECTION_NODE):
            yield child.data
        elif child.nodeType == Node.ELEMENT_NODE:
            if child.namespaceURI == TEXT and child.localName in ('p', 'h', 's', 'tab', 'line-break'):
                yield '\0'  # Separate nested paragraphs and explicit whitespace, not styled runs.
            else:
                yield from paragraph_text(child)


def reject_domicile(name, doc):
    paragraphs = (el for el in doc.getElementsByTagName('*') if el.namespaceURI == TEXT and el.localName in ('p', 'h'))
    error = f'domicilio no permitido en {name}'
    for number, paragraph in enumerate(paragraphs, 1):
        if 'domicilio' in ''.join(paragraph_text(paragraph)).casefold():
            raise ProofError(f'{error}, párrafo {number}; quitá la mención en Writer')
    if 'domicilio' in doc.toxml().casefold():
        raise ProofError(f'{error}; quitá la mención en Writer')


def validate_package(source):
    members = source.infolist()
    if (not members or members[0].filename != 'mimetype' or members[0].compress_type != ZIP_STORED
            or members[0].header_offset != 0 or members[0].extra or source.read(members[0]) != MIMETYPE.encode()):
        raise ValueError('mimetype')
    parts = {member.filename: source.read(member) for member in members}
    if len(parts) != len(members):
        raise ValueError('duplicate package part')
    if any(MACRO_PATH.search(name) for name in parts):
        raise ProofError(MACRO_ERROR)
    docs = {name: parse_xml(raw) for name, raw in parts.items() if name.lower().endswith('.xml')}
    for name, expected in PART_ROOTS.items():
        root = docs[name].documentElement
        if (root.namespaceURI, root.localName) != expected:
            raise ValueError('package root')
    entries = docs[INDEX].getElementsByTagNameNS(MANIFEST, 'file-entry')
    media_types = {el.getAttributeNS(MANIFEST, 'full-path'): el.getAttributeNS(MANIFEST, 'media-type') for el in entries}
    if (any(MACRO_PATH.search(name) for name in media_types)
            or any('sun.star.basic' in mime.lower() for mime in media_types.values())):
        raise ProofError(MACRO_ERROR)
    if (len(media_types) != len(entries) or media_types.get('/') != MIMETYPE
            or not {MAIN, STYLES, 'meta.xml'} <= media_types.keys()):
        raise ValueError('manifest')
    for name, doc in docs.items():
        validate_links(doc, name, parts)
    return parts, docs[MAIN], docs[STYLES]


def render(path, kind, values, acta_entry, omit, *, contract_de_el, label_text=LABEL):
    try:
        if path.suffix.lower() == '.docx':
            raise ProofError('no se admite .docx; guardá la plantilla como .odt en Writer')
        if path.suffix.lower() != '.odt':
            raise ProofError('extensión distinta de .odt; guardá la plantilla como .odt en Writer')
        if not S_ISREG(path.stat().st_mode):
            raise ValueError('not a regular file')
        template_bytes = path.read_bytes()
        buffer = BytesIO()
        with ZipFile(BytesIO(template_bytes)) as source:
            parts, doc, styles = validate_package(source)
            containers = [el for el in elements(doc.documentElement) if (el.namespaceURI, el.localName) == (OFFICE, 'body')]
            bodies = list(elements(containers[0])) if len(containers) == 1 else []
            if len(bodies) != 1 or (bodies[0].namespaceURI, bodies[0].localName) != (OFFICE, 'text'):
                raise ValueError('document body')
            body = bodies[0]
            if kind == 'appe':
                remove_appe_leading_number(doc, body, styles)
            replace_markers(body, values, omit, contract_de_el=contract_de_el)
            for name, part in ((MAIN, doc), (STYLES, styles)):
                changed = False
                for page in part.getElementsByTagNameNS(STYLE, 'master-page'):
                    changed |= replace_markers(page, values, contract_de_el=contract_de_el)
                if name == STYLES and changed:
                    parts[STYLES] = styles.toxml(encoding='UTF-8')
            if kind == 'acta_consejo':
                append_acta(doc, body, styles, acta_entry)
            label = fragment(doc, f'<text:p xmlns:text="{TEXT}"/>')
            label.appendChild(doc.createTextNode(label_text))
            body.appendChild(label)
            reject_domicile(MAIN, doc)
            reject_domicile(STYLES, styles)
            parts[MAIN] = doc.toxml(encoding='UTF-8')
            with ZipFile(buffer, 'w') as draft:
                draft.comment = source.comment
                for member in source.infolist():
                    draft.writestr(member, parts[member.filename])
        return template_bytes, buffer.getvalue()
    except FileNotFoundError:
        raise ProofError('falta el archivo; revisá la ruta .local del catálogo') from None
    except (OSError, BadZipFile, CompressionError, EOFError, ExpatError, KeyError, RuntimeError, ValueError):
        raise ProofError('paquete ODT ilegible o inválido; reabrí y guardá una copia .odt válida') from None


def templates(catalog, tramite):
    try:
        data = json.loads(catalog.read_text(encoding='UTF-8'))
        entries = {kind: data[tramite][kind] for kind in TRAMITE_KINDS[tramite]}
        if tramite == 'adjudicacion':
            entries['acta_consejo'] = data['acta_consejo']
        return {kind: catalog.parent / entry['local'] for kind, entry in entries.items()}
    except (OSError, KeyError, TypeError, ValueError):
        raise ProofError('catálogo local inválido; se requieren rutas .local') from None


def prepare_templates(args, count):
    tramite = args.tramite
    case = TRAMITE_CASES[tramite]
    values, bare_names, acta_entry = fixture(args.genero, count, args.sin_croquis, tramite, case, args.sin_pago)
    contract_de_el = args.genero in ('masculino', 'mixto')
    optional = {'informe': 'CONFOR_FS', 'resolucion': 'CONFOR_PFO_RESOL'} if args.sin_conformidad else {}
    drafts, report = {}, []
    digest = sha256()
    for kind, path in sorted(templates(args.catalog, tramite).items()):
        variants = values
        if kind == 'notificacion':  # An independent honorific precedes the bare names.
            variants = dict(values, ADJ_NyA=bare_names)
        try:
            template_bytes, draft = render(path, kind, variants, acta_entry, optional.get(kind),
                                           contract_de_el=contract_de_el, label_text=draft_label(case))
        except ProofError as error:
            report.append(f'error: {kind}: {error}')
        else:
            drafts[f'{kind}.odt'] = draft
            digest.update(template_bytes)
            report.append(f'ok: {kind}')
    return drafts, digest.hexdigest(), report, case


def history_record(case, plantillas, acta=None):
    # The acta checksum lets us verify the previous singleton before refreshing it.
    record = {case: {'estado': DRAFT, 'plantillas': plantillas}}
    if acta is not None:
        record[case]['acta'] = sha256(acta).hexdigest()
    return (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()


def revision_name(number):
    return f'revision-{number:03d}'


def next_revision(output, case, acta, drafts, plantillas):
    invalid = ProofError('la salida no es una carpeta de esta prueba')
    if output.is_symlink() or (output.exists() and not output.is_dir()):
        raise invalid
    entries = {p.name for p in output.iterdir()} if output.exists() else set()
    if not entries:
        return 1, None, None
    singletons = {HISTORY} if acta is None else {ACTA, HISTORY}
    revisions = {revision_name(n) for n in range(1, len(entries) - len(singletons) + 1)}
    if not revisions or entries != revisions | singletons:
        raise invalid
    for name in singletons:
        path = output / name
        if path.is_symlink() or not path.is_file():
            raise invalid
    old_history = (output / HISTORY).read_bytes()
    try:
        old_revision = json.loads(old_history)[case]['plantillas']
        if not re.fullmatch('[0-9a-f]{64}', old_revision):
            raise ValueError('template hash')
    except (KeyError, TypeError, ValueError):
        raise invalid from None
    old_acta = (output / ACTA).read_bytes() if acta is not None else None
    if (old_history != history_record(case, old_revision, old_acta)
            or (acta is not None and old_revision == plantillas and old_acta != acta)):
        raise invalid
    for name in revisions:
        path = output / name
        if path.is_symlink() or not path.is_dir() or {p.name for p in path.iterdir()} != drafts.keys():
            raise invalid
        if any(p.is_symlink() or not p.is_file() for p in path.iterdir()):
            raise invalid
    return len(revisions) + 1, old_acta, old_history


def main():
    parser = argparse.ArgumentParser(description='Prueba estructural local de Adjudicación o Escrituración con datos ficticios.',
                                     epilog='Se rechazan plantillas que producirían menciones de domicilio.')
    parser.add_argument('--output', required=True, type=Path, help='Carpeta descartable: nueva, vacía o de esta prueba.')
    parser.add_argument('--catalog', default=CATALOG, type=Path,
                        help='Catálogo de .odt locales editables; por defecto plantillas-piloto.json en la raíz.')
    parser.add_argument('--tramite', choices=('adjudicacion', 'escrituracion'), default='adjudicacion',
                        help='Trámite a generar (por defecto, adjudicacion).')
    parser.add_argument('--sin-croquis', action='store_true', help='Omití la cláusula del croquis del informe y la resolución.')
    parser.add_argument('--sin-conformidad', action='store_true', help='Omití el párrafo de conformidad del informe y la resolución.')
    parser.add_argument('--sin-pago', action='store_true', help='Omití la mención de precio cancelado en la Escrituración.')
    parser.add_argument('--genero', choices=('femenino', 'masculino', 'mixto'), default='femenino',
                        help='Género de los adjudicatarios ficticios (por defecto, femenino).')
    parser.add_argument('--plural', action='store_true', help='Usá dos adjudicatarios ficticios en vez de uno.')
    parser.add_argument('--personas', type=int, choices=(1, 2, 3), default=None,
                        help='Cantidad de adjudicatarios ficticios (por defecto, 1; --plural equivale a 2).')
    args = parser.parse_args()
    if args.genero == 'mixto' and not args.plural and args.personas is None:
        parser.error('--genero mixto requiere --plural')
    if args.personas is not None and args.plural and args.personas != 2:
        parser.error('--plural equivale a --personas 2; no los combines con otro valor')
    count = args.personas if args.personas is not None else (2 if args.plural else 1)
    if args.genero == 'mixto' and count != 2:
        parser.error('--genero mixto requiere exactamente dos adjudicatarios')
    output = args.output.absolute()
    try:
        drafts, plantillas, report, case = prepare_templates(args, count)
        if len(drafts) != len(report):
            print(*report, sep='\n', file=sys.stderr)
            return 1
        acta = drafts.pop(ACTA) if args.tramite == 'adjudicacion' else None
        number, old_acta, old_history = next_revision(output, case, acta, drafts, plantillas)
        print(*report, sep='\n')
        folder = output / revision_name(number)
        output.mkdir(exist_ok=True)
        folder.mkdir()
        for name, raw in drafts.items():
            with (folder / name).open('xb') as file:
                file.write(raw)
        pending = [(HISTORY, old_history, history_record(case, plantillas, acta))]
        if acta is not None:
            pending.insert(0, (ACTA, old_acta, acta))
        for name, old, raw in pending:
            if old != raw:
                with (output / name).open('xb' if old is None else 'wb') as file:
                    file.write(raw)
    except (ProofError, OSError) as error:
        print(f'error: {error if isinstance(error, ProofError) else "no se pudo usar la carpeta de salida"}', file=sys.stderr)
        return 1
    summary = f'{DRAFT} | {case}\nRevisión: {folder}\n'
    if acta is not None:
        summary += f'Acta: {output / ACTA}\n'
    print(summary + f'Historial: {output / HISTORY}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
