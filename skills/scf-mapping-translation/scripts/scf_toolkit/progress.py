"""Single-writer checkpoints: the state is itself a ledger, never an export shortcut."""
from .common import load, require, write_json
from .ledger import inspect_inventory, validate
from .workbook import reference_layout


SECTIONS = ('obligations', 'search_reviews', 'mappings', 'no_matches', 'coverage_reviews')


def checkpoint(state, batch, catalog, inventory, catalog_hash, inventory_hash, persian_xlsx=None, template=None):
    requirements = inventory['requirements']
    keys = list(inspect_inventory(inventory))

    def check_prefix(doc):
        completed = {(o['source_id'], o['fde_id']) for o in doc['obligations']}
        count = len(completed)
        require(completed == set(keys[:count]), 'Checkpoint must follow inventory order without gaps')
        prefix = dict(inventory, requirements=requirements[:count])
        report, _ = validate(doc, catalog, prefix, catalog_hash, inventory_hash, persian_xlsx)
        require(not report['errors'], 'Checkpoint blocked: ' + '; '.join(report['errors']))
        return count

    current, count = None, 0
    if state.exists():
        current = load(state)
        require(isinstance(current, dict), 'Invalid checkpoint')
        count = check_prefix(current)
    pinned = current if current is not None else batch
    if pinned is not None and pinned['metadata']['profile'].get('extension') == 'ASCF':
        reference_layout(template, pinned['metadata'])
    if batch is not None:
        require(batch.get('pending') == [] and 'output_rows' not in batch,
                'Submit only completed decisions without cached output rows')
        require(all(isinstance(batch.get(key), list) for key in SECTIONS), 'Batch arrays missing')
        if current is not None:
            require(batch['metadata'] == current['metadata'] and batch.get('schema_version') == current.get('schema_version'),
                    'Checkpoint metadata changed')
            require(all((o['source_id'], o['fde_id']) not in keys[:count] for o in batch['obligations']),
                    'Batch cannot reopen a completed requirement')
            for key in SECTIONS:
                current[key].extend(batch[key])
        else:
            current = batch
        new_count = check_prefix(current)
        require(new_count > count, 'Batch must add a new requirement')
        count = new_count
        write_json(state, current)
    return {'status': 'COMPLETE' if count == len(keys) else 'IN_PROGRESS',
            'completed': count, 'total': len(keys),
            'next': dict(zip(('source_id', 'fde_id'), keys[count])) if count < len(keys) else None,
            'semantic_correctness_verified_by_code': False}
