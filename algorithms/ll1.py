from .grammar import END, EPSILON


def first_sequence(symbols, first):
    result = set()
    for symbol in symbols:
        symbol_first = first.get(symbol, {symbol})
        result.update(symbol_first - {EPSILON})
        if EPSILON not in symbol_first:
            return result
    result.add(EPSILON)
    return result


def make_first_sets(grammar):
    first = {symbol: set() for symbol in grammar.nonterminals}
    changed = True
    while changed:
        changed = False
        for rule in grammar.productions:
            added = first_sequence(rule.rhs, first) - first[rule.lhs]
            if added:
                first[rule.lhs].update(added)
                changed = True
    return first


def make_follow_sets(grammar, first):
    follow = {symbol: set() for symbol in grammar.nonterminals}
    follow[grammar.start].add(END)
    transfers = {}
    for rule in grammar.productions:
        for index, symbol in enumerate(rule.rhs):
            if symbol in follow:
                suffix_first = first_sequence(rule.rhs[index + 1:], first)
                follow[symbol].update(suffix_first - {EPSILON})
                if EPSILON in suffix_first:
                    transfers[rule.lhs, symbol] = None

    changed = True
    while changed:
        changed = False
        for source, target in transfers:
            added = follow[source] - follow[target]
            if added:
                follow[target].update(added)
                changed = True
    return follow


def find_left_recursion(grammar, first):
    left = {symbol: set() for symbol in grammar.nonterminals}
    for rule in grammar.productions:
        for symbol in rule.rhs:
            if symbol not in left:
                break
            left[rule.lhs].add(symbol)
            if EPSILON not in first[symbol]:
                break

    recursive = []
    for start in left:
        pending = list(left[start])
        seen = set()
        while pending:
            symbol = pending.pop()
            if symbol == start:
                recursive.append(start)
                break
            if symbol not in seen:
                seen.add(symbol)
                pending.extend(left[symbol] - seen)
    return recursive


def compute_sets(grammar):
    first = make_first_sets(grammar)
    return {
        'first': first,
        'follow': make_follow_sets(grammar, first),
        'nullable': [symbol for symbol, values in first.items() if EPSILON in values],
    }


def analyze_ll1(grammar, steps=None):
    sets = compute_sets(grammar)
    first, follow = sets['first'], sets['follow']
    table = {}
    select = []
    empty_alternatives = {}
    for rule in grammar.productions:
        rule_first = first_sequence(rule.rhs, first)
        lookaheads = rule_first - {EPSILON}
        if EPSILON in rule_first:
            lookaheads.update(follow[rule.lhs])
            if not follow[rule.lhs]:
                empty_alternatives.setdefault(rule.lhs, []).append(rule.id)
        select.append(lookaheads)
        for terminal in sorted(lookaheads):
            table.setdefault((rule.lhs, terminal), []).append(rule.id)

    if steps is not None:
        for symbol in reversed(grammar.nonterminals):
            for rule_id in grammar.by_lhs[symbol]:
                rule = grammar.productions[rule_id]
                changes = [('ll', symbol, terminal, [rule.rhs_text()]) for terminal in sorted(select[rule_id])]
                if changes:
                    steps.append((f'Добавляем правило {rule.text()}', changes))

    conflicts = [
        {'nonterminal': symbol, 'terminal': terminal, 'rules': rules}
        for (symbol, terminal), rules in table.items() if len(rules) > 1
    ]
    conflicts.extend(
        {'nonterminal': symbol, 'terminal': EPSILON, 'rules': rules}
        for symbol, rules in empty_alternatives.items() if len(rules) > 1
    )
    recursive = find_left_recursion(grammar, first)
    return {
        **sets, 'select': select, 'table': table, 'conflicts': conflicts,
        'left_recursive': recursive, 'is_ll1': not conflicts and not recursive,
    }
