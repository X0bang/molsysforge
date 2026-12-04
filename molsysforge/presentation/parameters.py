"""Bilingual requested/submitted parameter views, never raw website controls."""

from ..locales.i18n import t


def _number(value):
    return f'{value:.4g}' if isinstance(value, (int, float)) and not isinstance(value, bool) else t('settings.not_recorded')


def _mixture(rows):
    if not rows:
        return t('settings.not_recorded')
    return t('settings.mixture', names=':'.join(row['lipid'] for row in rows),
             parts=':'.join(_number(row['parts']) for row in rows),
             percentages=':'.join(_number(100 * row['fraction']) + '%' for row in rows))


def _exact(value):
    return f'{value:g}' if isinstance(value, (int, float)) and not isinstance(value, bool) else t('settings.not_recorded')


def _flag(value):
    return t('settings.on') if value is True else t('settings.off') if value is False else t('settings.not_recorded')


def _web(membrane, ions, simulation):
    """builder: web: lipid counts or box length instead of the API margin, plus step-6 options."""
    size = membrane.get('size')
    lines = [t('report.web_size_counts' if size == 'counts' else 'report.web_size_length' if size == 'length' else 'report.web_size_unknown',
               length=_number(membrane.get('length_A')), water=_number(membrane.get('water_padding_A'))),
             t('report.web_ions', placement=t('settings.placement.' + ions['placement']) if ions.get('placement') in ('distance', 'monte_carlo')
               else t('settings.not_recorded'))]
    ensemble = simulation.get('ensemble')
    if ensemble == 'npgt':
        ensemble = t('settings.npgt', tension=_number(simulation.get('surface_tension')))
    lines.append(t('report.web_simulation', force_field=t('settings.force_field.' + simulation['force_field'])
                   if simulation.get('force_field') in ('c36m', 'c36') else t('settings.not_recorded'),
                   engines=', '.join(simulation.get('engines') or []) or t('settings.not_recorded'),
                   temperature=_exact(simulation.get('temperature_K')),
                   ensemble=(ensemble or t('settings.not_recorded')).upper() if ensemble in ('nvt', 'npt', 'npat') else ensemble or t('settings.not_recorded'),
                   hmr=_flag(simulation.get('hmr')), wyf=_flag(simulation.get('wyf'))))
    return lines


def _model(settings):
    membrane, ions = settings.get('membrane', {}), settings.get('ions', {})
    orientation = settings.get('orientation')
    lines = [t('report.leaflets', upper=_mixture(membrane.get('upper')), lower=_mixture(membrane.get('lower'))),
             t('report.salt', salt=ions.get('type') or t('settings.not_recorded'), concentration=_number(ions.get('concentration_M')),
               orientation=t('settings.orientation.' + orientation) if orientation in ('ppm', 'prepared') else t('settings.not_recorded'))]
    if settings.get('builder') == 'web':
        return lines + _web(membrane, ions, settings.get('simulation', {}))
    return lines + [t('report.padding', margin=_number(membrane.get('margin_A')), water=_number(membrane.get('water_padding_A')))]


def _terminal(value):
    return value or t('settings.not_recorded')


def _change(requested, submitted):
    if requested and submitted and requested != submitted:
        return t('settings.change', requested=requested, submitted=submitted)
    return _terminal(submitted)


def parameter_lines(summary):
    if not isinstance(summary, dict) or summary.get('schema_version') != 1:
        return []
    requested = summary['requested']
    lines = [t('settings.requested'), *_model(requested)]
    defaults = requested['terminals']['defaults']
    if any(defaults.values()):
        lines.append(t('settings.defaults', n=_terminal(defaults.get('n_terminal')), c=_terminal(defaults.get('c_terminal'))))
    overrides = requested['terminals']['chains']
    for row in overrides[:20]:
        lines.append(t('settings.request_chain', chain=row['chain'], n=_terminal(row.get('n_terminal')),
                       c=_terminal(row.get('c_terminal'))))
    if len(overrides) > 20:
        lines.append(t('settings.more_chains', count=len(overrides) - 20))
    preparation = summary['submission']['preparation']
    status, rows = preparation['status'], preparation['chains']
    label = {'response_received': 'submitted', 'recorded': 'recorded', 'submission_unknown': 'unknown',
             'adjustment_record': 'adjustments', 'missing': 'missing', 'unavailable': 'unavailable',
             'invalid_record': 'invalid', 'conflicting_record': 'invalid'}.get(status, 'invalid')
    lines.append(t('settings.terminals.' + label))
    for row in rows[:20]:
        chain = row['chain']
        if 'prepared_chain' in row:
            source = row['source_chain']
            chain = t('fragment.chain_label', chain=chain, fragment=row['prepared_chain'],
                      source=source.get('segment') or source.get('chain') or str(source['polymer_block']))
        lines.append(t('settings.submitted_chain', chain=chain,
            n=_change(row.get('requested_n_terminal'), row.get('n_terminal')),
            c=_change(row.get('requested_c_terminal'), row.get('c_terminal'))))
    if len(rows) > 20:
        lines.append(t('settings.more_chains', count=len(rows) - 20))
    membrane = summary['submission']['membrane']
    settings = membrane.get('settings')
    if settings:
        # Requested terminal overrides are a separate section, not API lipids.
        same = settings == {key: value for key, value in requested.items() if key != 'terminals'}
        if membrane['status'] == 'response_received':
            lines.append(t('settings.membrane_same' if same else 'settings.membrane_submitted'))
            if not same:
                lines.extend(_model(settings))
        else:
            key = ('settings.membrane_unknown' if membrane['status'] == 'submission_unknown' else
                   'settings.membrane_invalid' if membrane['status'] in ('invalid_record', 'conflicting_record') else 'settings.membrane_recorded')
            lines.append(t(key))
            lines.extend(_model(settings))
    return lines
