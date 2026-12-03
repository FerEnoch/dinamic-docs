"""Adapt the v1 form columns to the engine's marker values.

The derivation mirrors the engine fixture exactly (proved by parity tests) but
reads every value from the form. The fixture's household clause carries the word
«ficticio»; production wording does not, so GRUPO_FLIAR is the one marker whose
template legitimately differs from the engine fixture.
"""
import re
import zipfile
from xml.etree import ElementTree

from app import form_schema
from app.engine_loader import engine

RESIDENCE = 'quien también reside'
CONSENTS = 'manifiesta'
SIT_PAGO_SENTENCE = '. Asimismo, comunica que se encuentra cancelado el precio de adjudicación'


def _clean(form):
    if not isinstance(form, dict):
        raise ValueError('el borrador debe ser un objeto con las columnas del formulario')
    unknown = set(form) - set(form_schema.COLUMNS) - {'tramite'}
    if unknown:
        raise ValueError(f'columnas desconocidas: {", ".join(sorted(unknown))}')
    return {column: str(form.get(column, '')).strip() for column in form_schema.COLUMNS}


def _require(form):
    missing = sorted(column for column in form_schema.REQUIRED if not form[column])
    if missing:
        raise ValueError(f'faltan datos obligatorios: {", ".join(missing)}')


def _check_options(form):
    for column, choices in form_schema.OPTIONS.items():
        if form[column] and form[column] not in choices:
            raise ValueError(f'{column}: valor no válido, se espera {" o ".join(choices)}')


def _check_unavailable(tramite, form):
    blocked = form_schema.unavailable_columns(tramite, form)
    filled = sorted(column for column in blocked if form[column])
    if filled:
        raise ValueError(f'columnas que no aplican con datos: {", ".join(filled)}')


def _persons(form):
    try:
        count = int(form['U'])
    except ValueError:
        raise ValueError('U: se espera un número de personas') from None
    if not form_schema.PERSON_LIMITS[0] <= count <= form_schema.PERSON_LIMITS[1]:
        raise ValueError(f'U: se espera entre {form_schema.PERSON_LIMITS[0]} y '
                         f'{form_schema.PERSON_LIMITS[1]} personas')
    listed = {}
    for column in ('W', 'X', 'Y', 'Z', 'AA'):
        items = [item.strip() for item in form[column].split(' y ')] if form[column] else []
        if len(items) not in (0, count):
            raise ValueError(f'{column}: se esperan {count} valores separados por « y »')
        listed[column] = items or [''] * count
    people = []
    for index in range(count):
        raw_name = listed['W'][index]
        if ', ' not in raw_name:
            raise ValueError(f'W: se espera «Apellido, Nombre» en la persona {index + 1}')
        surname, given = raw_name.split(', ', 1)
        if not listed['X'][index]:
            raise ValueError(f'X: falta el documento de la persona {index + 1}')
        people.append({'given': given, 'surname': surname, 'dni': listed['X'][index],
                       'cuil': listed['Y'][index], 'maternal': listed['Z'][index],
                       'civil': listed['AA'][index]})
    return count, people


def _clause(block, text):
    """Return the clause text when the block is filled, else empty."""
    return text if block else ''


def build(tramite, form):
    """Return (values, bare_names, acta_entry) for the engine, from form data."""
    if tramite not in form_schema.TRAMITES:
        raise ValueError(f'trámite desconocido: {tramite}')
    form = _clean(form)
    _require(form)
    _check_options(form)
    _check_unavailable(tramite, form)
    count, people = _persons(form)

    masculino = form['V'] == 'Masculino'
    plural = count > 1
    article, ending = ('el', 'o') if masculino else ('la', 'a')
    group = ('los' if masculino else 'las') if plural else article
    suffix = 's' if plural else ''
    indirect = 'al' if group == 'el' else f'a {group}'
    adjud = f'adjudicatari{ending}{suffix}'

    bare, names, identities, details, acta = [], [], [], [], []
    for person in people:
        person_article, title, person_ending = ('el', 'Sr.', 'o') if masculino else ('la', 'Sra.', 'a')
        name = f'{person["surname"].upper()}, {person["given"]}'
        titled = f'{person_article} {title} {name}'
        dni = f'D.N.I. N° {person["dni"]}'
        identity = f'{titled}, {dni}'
        bare.append(name)
        names.append(titled)
        identities.append(identity)
        segments = [identity]
        if person['cuil']:
            segments.append(f'CUIL N° {person["cuil"]}')
        if person['maternal']:
            segments.append(f'apellido materno {person["maternal"]}')
        if person['civil']:
            segments.append(f'de estado civil {person["civil"]}')
        details.append(', '.join(segments))
        if plural:
            acta.append(f'{person_article} {title} {person["surname"].upper()}, {person["given"]}, {dni}')
        else:
            acta.append(f'{title.lower()} {person["surname"]} {person["given"]}, {dni}')

    adj_names = engine.join_y(names)
    de_adj_names = f'del {adj_names[3:]}' if masculino else f'de {adj_names}'
    form_details = engine.join_comma_y(details) + ','
    if tramite == 'escrituracion':
        if plural:
            holder = 'de los adjudicatarios, ' if masculino else 'de las adjudicatarias, '
        else:
            holder = 'del adjudicatario, ' if masculino else 'de la adjudicataria, '
        final = holder + form_details
    else:
        final = form_details

    croquis_clause = ', y con croquis de relevamiento de la vivienda'
    household = (' junto a su grupo familiar' if form['AB'] == 'Sí' else '')
    grupo_fliar = ((', quienes residen' if plural else ', quien reside') + household) if household else ''
    conformidad = form['AC'] == 'Sí'

    values = {
        'ACRED_POSESION_DOCUMENTACION': _clause(form['AJ'], f', y demás documentación adjunta a fs. {form["AJ"]},'),
        'ACRED_POSESION_DOCUMENTACION_RESOL': _clause(form['AJ'], ', y demás documentación adjunta,'),
        'ADJ_NyA': adj_names, 'ADJ_PERS': engine.join_y(identities),
        'ADJ_PERS_FINAL': final, 'ADJ_PERS_FINAL_APPE': form_details,
        'AL_A-LA_ADJUD_GENERO': f'{indirect} {adjud}', 'AL_A_LA_ADJUD_GENERO': f'{indirect} {adjud}',
        'ANTEC_ANT_ADJ': form['H'],
        'ANTEC_DOCS_FS': _clause(form['G'], f' (vid. fs. {form["G"]})'), 'ANTEC_FS': form['F'],
        'ANTEC_INFO': form['E'],
        'ANT_CONSTATACION': _clause(form['AI'], f' mediante anterior constatación de fs. {form["AI"]}'),
        'ANT_CONSTATACION_RESOL': _clause(form['AI'], ' mediante anterior constatación'),
        'AVALUO_FISCAL': form['R'],
        'CARATULA_EXPTE': form['C'],
        'CONFOR_FS': form['AF'] if conformidad else '',
        'CONFOR_PFO_RESOL': (f'Que {form["AE"]}, {RESIDENCE} en la vivienda en cuestión, {CONSENTS} su '
                             'conformidad respecto a la continuidad de los trámites tendientes a la '
                             'Regularización Dominial del inmueble, y al correspondiente otorgamiento de '
                             f'la Escritura Pública traslativa de dominio, a favor {de_adj_names}.'
                             if conformidad else ''),
        'CROQUIS': _clause(form['AM'], f'{croquis_clause} a fs. {form["AM"]}'),
        'CROQUIS_RESOL': _clause(form['AM'], croquis_clause),
        'DEL_DE-LOS_OCUPANTE-S': 'de los ocupantes', 'DEL_DE_LOS_OCUPANTE_S': 'de los ocupantes',
        'DOMINIO': form['S'], 'EL_LA_ADJUD_GENERO': f'{group} {adjud}',
        'EL_LA_BENEF_GENERO': f'{group} beneficiari{ending}{suffix}', 'FECHA_CONSTATACION': form['AG'],
        'FIRMANTES': form['AE'] if conformidad else '',
        'FS_CONSTATACION': form['AH'], 'FS_DDJJ': form['AN'],
        'FS_GEO_y_FS_SCIT': form['T'], 'FS_NEGCIT': form['AO'], 'FS_PLANILLA_SOCIAL': form['AL'],
        'GRUPO_FLIAR': grupo_fliar,
        'INFO_SOC': _clause(form['AK'], f'a fs. {form["AK"]}, '), 'LOTE_ANTERIOR': '',
        'LOTE_MANZ': form['M'], 'LOTE_MANZ_NOTIFICACION': form['M'],
        'MANIFESTACION': CONSENTS, 'N': 'n' if plural else '', 'NUMERO_EXPTE': form['B'],
        'O_A_ADJ_GENERO': f'notificad{ending}{suffix}', 'PADRON_MUNIC': form['P'],
        'PARTIDA_INM': form['Q'],
        'PLANO_NUM': form['N'], 'PLANO_OBJ': form['O'], 'RESIDENCIA': RESIDENCE,
        'RESPONSABLE': form['AP'], 'S': suffix,
        'SIT_PAGO': _clause(form['I'], SIT_PAGO_SENTENCE),
        'SR_SRA_ADJ_GENERO': ('Señores' if masculino else 'Señoras') if plural
                             else ('Señor' if masculino else 'Señora'),
        'VECINAL': form['L'],
    }

    occupants = 'sus actuales ocupantes' if plural else 'su actual ocupante'
    entry_text = (
        f'{form["B"]}: Por el que se pretende la Regularización Dominial del inmueble identificado como '
        f'{form["M"]}, de la vecinal denominada “{form["L"]}” de esta ciudad, con las medidas, superficie y '
        f'linderos que surgen del plano de {form["O"]} Nº {form["N"]}, en el que se aconseja adjudicar dicho '
        f'inmueble a favor de {occupants}, {engine.join_comma_y(acta)}, para así, una vez cancelado el precio '
        'de venta, proceder al otorgamiento de la Escritura Pública traslativa de dominio, con el fin de '
        'poder dar continuidad al Programa de Regularización Dominial enmarcado en la Ordenanza Nº 11.631.-'
    ) 
    return values, engine.join_y(bare), entry_text


def extract_text(odt_path):
    """Paragraph texts of an ODT, for verification helpers."""
    with zipfile.ZipFile(odt_path) as archive:
        root = ElementTree.fromstring(archive.read('content.xml'))
    namespace = '{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
    return [''.join(node.itertext()) for node in root.iter(f'{namespace}p')]
