from algorithms.ambiguity import describe_variant
from visualization import tree_svg


def lr_items(result):
    return {'rules': [(rule.lhs, rule.rhs) for rule in result['productions']],
            'states': [[(item.rule, item.dot, item.lookahead) for item in state] for state in result['states']]}


def tree_frame(study, index, step=None):
    steps = study.get_steps(index)
    if step is None:
        step = len(steps)
    if not 0 <= step <= len(steps):
        return None

    if step:
        frame = steps[step - 1]
        partial = frame['tree']
        rule = frame['rule']
    else:
        start = study.analysis['grammar'].start
        partial = {'symbol': start, 'pending': True}
        rule = ''
    svg, error = tree_svg(partial)
    if error:
        return {'error': error}
    return {'svg': svg, 'step': step, 'total': len(steps), 'rule': rule}


VARIANT_REASONS = {
    'witness': 'Эта цепочка получена по разным левосторонним выводам.',
    'complete': 'В рассмотренных вариантах найден один вывод этой цепочки.',
    'expanded': 'В форме остались нетерминалы. Перебор продолжил её раскрытие.',
    'step_limit': 'Эта форма достигла заданного предела шагов вывода.',
    'node_limit': 'Лимит вариантов остановил раскрытие этой формы.',
    'pruned': 'Продолжения превышают заданную длину или не выводят терминальную цепочку.',
}


def variant_view(study, index, detailed=False):
    grammar = study.analysis['grammar']
    variant_index = study.ambiguity['order'][index]
    form, rules, status = describe_variant(grammar, study.ambiguity['variants'], variant_index)
    result = {'number': index + 1, 'form': form, 'suitable': status == 'witness'}
    if detailed:
        result['reason'] = VARIANT_REASONS[status]
        result['rules'] = [rule.text() for rule in rules]
    return result
