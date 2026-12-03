"""Stable v1 form contract: groups, required columns, options and availability.

Labels and guidance mirror row 1 of the local workbook, as rendered by the
windows-pilot prototype. Columns AS (e-mail) and D (procedure) were eliminated:
the procedure is the trámite choice and e-mail is not collected.
"""

GROUPS = [
    {'id': 'expediente', 'title': 'Expediente y responsable', 'columns': ['B', 'C', 'AP']},
    {'id': 'antecedentes', 'title': 'Antecedentes y pagos', 'columns': ['E', 'F', 'G', 'H', 'I']},
    {'id': 'inmueble', 'title': 'Datos del inmueble', 'columns': ['L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T']},
    {'id': 'beneficiarios', 'title': 'Beneficiarios y grupo familiar',
     'columns': ['U', 'V', 'W', 'X', 'Y', 'Z', 'AA', 'AB']},
    {'id': 'conformidades', 'title': 'Conformidades', 'columns': ['AC', 'AD', 'AE', 'AF']},
    {'id': 'constataciones', 'title': 'Constataciones y documentación social',
     'columns': ['AG', 'AH', 'AI', 'AJ', 'AK', 'AL', 'AM', 'AN', 'AO']},
    {'id': 'no-aplican', 'title': 'Campos originales que no se usan en este piloto',
     'columns': ['J', 'K', 'AQ', 'AR']},
]

COLUMNS = ['B', 'C', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T',
           'U', 'V', 'W', 'X', 'Y', 'Z', 'AA', 'AB', 'AC', 'AD', 'AE', 'AF',
           'AG', 'AH', 'AI', 'AJ', 'AK', 'AL', 'AM', 'AN', 'AO', 'AP', 'AQ', 'AR']

LABELS = {
    'B': 'Número de expediente (completo)',
    'C': 'Carátula del expediente',
    'E': 'Informe de antecedentes',
    'F': 'Fs. del informe de antecedentes',
    'G': 'Fs. de la documentación antecedente',
    'H': 'Datos del adjudicatario anterior',
    'I': 'Datos del pago',
    'L': 'Vecinal',
    'M': 'Número de lote y de manzana',
    'N': 'Número de plano de mensura',
    'O': 'Objeto del plano',
    'P': 'Número de padrón municipal',
    'Q': 'Número de partida inmobiliaria provincial',
    'R': 'Avalúo fiscal provincial',
    'S': 'Dominio',
    'T': 'Fs. de los informes catastrales GEO y SCIT',
    'U': '¿Cuántas personas resultarán beneficiarias?',
    'V': 'Género de redacción para los documentos',
    'W': 'Beneficiario/a/s: nombre/s y apellido/s',
    'X': 'Número/s de documento/s',
    'Y': 'Número/s de CUIL',
    'Z': 'Apellido/s materno/s',
    'AA': 'Estado/s civil/es',
    'AB': '¿Vive/n junto a su grupo familiar?',
    'AC': '¿Alguna persona debe firmar conformidad?',
    'AD': '¿Cuántas personas firman la conformidad?',
    'AE': 'Quién firma la conformidad (nombre, tipo y número de documento)',
    'AF': 'Fs. donde se adjunta la conformidad firmada',
    'AG': 'Fecha de la última constatación realizada',
    'AH': 'Fs. donde se adjunta la última constatación',
    'AI': 'Fs. de constataciones anteriores (si hay)',
    'AJ': 'Fs. de documentación que acredita la posesión efectiva',
    'AK': 'Fs. del informe social escrito (si hay)',
    'AL': 'Fs. de las planillas sociales',
    'AM': 'Fs. del croquis de la vivienda (si hay)',
    'AN': 'Fs. de las declaraciones juradas de los beneficiarios',
    'AO': 'Fs. del informe negativo de propietario (SCIT) y demás documentación',
    'AP': 'Iniciales del responsable',
    'J': 'Precio efectivamente abonado (no aplica en este piloto)',
    'K': 'Monto de la redeterminación (no aplica en este piloto)',
    'AQ': 'Precio abonado (no aplica en este piloto)',
    'AR': 'Monto a redeterminar (no aplica en este piloto)',
}

REQUIRED = {'B', 'C', 'M', 'U', 'V', 'W', 'AP'}
OPTIONS = {
    'V': ['Femenino', 'Masculino'],
    'AB': ['Sí', 'No'],
    'AC': ['Sí', 'No'],
}
MULTILINE = {'E', 'H', 'I', 'O', 'S', 'AE'}
WIDE = {'C', 'E', 'H', 'I', 'O', 'S', 'W', 'AE', 'AJ', 'AO'}
NUMERIC = {'U', 'AD'}

ALWAYS_OFF = {'J', 'K', 'AQ', 'AR'}
CONDITIONAL_ON_AC = {'AD', 'AE', 'AF'}
PERSON_LIMITS = (1, 3)
TRAMITES = ('adjudicacion', 'escrituracion')

# UI hints only; they do not block data. The engine fixture proves that a
# previous holder (H) is valid in both trámites; v1 leaves it empty for a plain
# adjudicación without rescisión.
NOTES = {
    'H': 'En el caso de solo Adjudicación (sin rescisión), no completar.',
}


def unavailable_columns(tramite, form):
    """Columns that must be empty for this trámite given the current form data."""
    blocked = dict.fromkeys(ALWAYS_OFF, 'No aplica a los dos trámites del piloto.')
    if form.get('AC', '').strip() != 'Sí':
        blocked.update(dict.fromkeys(CONDITIONAL_ON_AC, 'Se habilita si alguien debe firmar conformidad.'))
    return blocked
