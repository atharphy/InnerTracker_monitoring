"""Build register-selectable dashboards using Grafana's existing Prometheus datasource."""
import json
from register_limits import REGISTER_LIMITS


def selectable(dashboard, kind):
    dashboard['uid'] = 'cmsit-' + kind
    dashboard['title'] = 'CMSIT ' + ('Parts' if kind == 'parts' else 'Interactive')
    dashboard['tags'] = ['cmsit', kind, 'all-registers']
    dashboard['templating'] = {'list': [{
        'name': 'register', 'label': 'Register', 'type': 'query',
        'datasource': {'type': 'prometheus', 'uid': 'prometheus'},
        'definition': 'label_values(cmsit_monitor_value, register)',
        'query': {'query': 'label_values(cmsit_monitor_value, register)', 'refId': 'register-values'},
        'refresh': 2, 'sort': 1, 'multi': False, 'includeAll': False,
        'current': {'text': 'INTERNAL_NTC_REL', 'value': 'INTERNAL_NTC_REL'},
        'options': []
    }]}
    for name, label, default in [('low_limit', 'Low limit', 'None'), ('high_limit', 'High limit', '20')]:
        dashboard['templating']['list'].append({
            'name': name, 'label': label, 'type': 'textbox', 'query': default,
            'current': {'text': default, 'value': default},
            'options': [{'text': default, 'value': default, 'selected': True}],
            'description': 'Enter a number, None for no bound, or Auto for this register’s configured limit.',
            'hide': 0, 'skipUrlSync': False
        })
    unit_query = 'label_values(cmsit_monitor_value{register="$register"}, unit)'
    dashboard['templating']['list'].append({
        'name': 'register_unit', 'label': 'Unit', 'type': 'query',
        'datasource': {'type': 'prometheus', 'uid': 'prometheus'},
        'definition': unit_query, 'query': {'query': unit_query, 'refId': 'register-units'},
        'current': {'text': 'C', 'value': 'C'}, 'options': [],
        'refresh': 2, 'sort': 1, 'multi': False, 'includeAll': False,
        'description': 'Display unit reported for the selected register; this does not convert values.'
    })
    init = '''
const selectedRegister = context.grafana.replaceVariables('$register');
cfg.register = selectedRegister;
const selectedLimits = REGISTER_LIMITS[selectedRegister] || {};
function selectedBound(name, fallback) {
  const raw = String(context.grafana.replaceVariables('$' + name)).trim();
  if (/^(none|null|)$/i.test(raw)) return null;
  if (/^auto$/i.test(raw) || raw.startsWith('$')) return fallback ?? null;
  const value = Number(raw);
  return Number.isFinite(value) ? value : (fallback ?? null);
}
cfg.min = selectedBound('low_limit', selectedLimits.min);
cfg.max = selectedBound('high_limit', selectedLimits.max);
const selectedUnit = context.grafana.replaceVariables('$register_unit');
cfg.unit = selectedUnit && !selectedUnit.startsWith('$') ? selectedUnit : (selectedLimits.unit || '');
'''.replace('REGISTER_LIMITS', json.dumps(REGISTER_LIMITS))
    for panel in dashboard['panels']:
        if panel.get('type') == 'text':
            panel['title'] = 'Selected register: $register'
            panel['options']['content'] = ('Register: $register · Low limit: $low_limit · High limit: $high_limit · Unit: $register_unit. '
                'Enter a numeric limit, None to disable a bound, or Auto to use the selected register’s configured limit. Unit changes the display label, not the values.')
        code = panel.get('options', {}).get('getOption')
        if code:
            # cfg must be initialized before resolving selection and thresholds.
            start = code.index('const cfg = ')
            json_start = start + len('const cfg = ')
            _, length = json.JSONDecoder().raw_decode(code[json_start:])
            end = json_start + length + 1
            code = code[:end] + init + code[end:]
            code = code.replace('labels.unit ?? cfg.unit ??', 'cfg.unit || labels.unit ||')
            panel['options']['getOption'] = code
            panel['title'] = panel['title'].rstrip(' []') + ' [$register_unit]'
    return dashboard
