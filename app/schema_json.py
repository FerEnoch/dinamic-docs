"""Print the form schema as JSON for the UI (single source of truth)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import form_schema  # noqa: E402

print(json.dumps({
    'tramites': form_schema.TRAMITES,
    'columns': form_schema.COLUMNS,
    'groups': form_schema.GROUPS,
    'labels': form_schema.LABELS,
    'required': sorted(form_schema.REQUIRED),
    'options': form_schema.OPTIONS,
    'multiline': sorted(form_schema.MULTILINE),
    'wide': sorted(form_schema.WIDE),
    'numeric': sorted(form_schema.NUMERIC),
    'notes': form_schema.NOTES,
    'alwaysOff': sorted(form_schema.ALWAYS_OFF),
    'conditionalOnAc': sorted(form_schema.CONDITIONAL_ON_AC),
}, ensure_ascii=False))
