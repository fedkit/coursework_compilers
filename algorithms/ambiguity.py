from array import array
from math import inf

from .grammar import EPSILON


STATUSES = ('', 'complete', 'witness', 'expanded', 'step_limit', 'node_limit', 'pruned')
STATUS_CODES = {status: index for index, status in enumerate(STATUSES)}


class VariantLog:
    def __init__(self):
        self.parents = array('i', [-1])
        self.rules = array('i', [-1])
        self.statuses = bytearray(1)

    def append(self, parent, rule_id):
        self.parents.append(parent)
        self.rules.append(rule_id)
        self.statuses.append(0)

    def mark(self, index, status):
        self.statuses[index] = STATUS_CODES[status]

    def trim(self, size):
        del self.parents[size:]
        del self.rules[size:]
        del self.statuses[size:]

    def __len__(self):
        return len(self.parents)


def variant_rules(variants, index):
    rules = []
    while variants.parents[index] != -1:
        rules.append(variants.rules[index])
        index = variants.parents[index]
    rules.reverse()
    return rules


def form_from_rules(grammar, rule_ids):
    pending = [grammar.start]
    terminals = []
    for rule_id in rule_ids:
        while pending[-1] not in grammar.by_lhs:
            terminals.append(pending.pop())
        pending.pop()
        pending.extend(reversed(grammar.productions[rule_id].rhs))
    return terminals + pending[::-1]


def describe_variant(grammar, variants, index):
    history = variant_rules(variants, index)
    form = form_from_rules(grammar, history)
    rules = [grammar.productions[rule_id] for rule_id in history]
    return ' '.join(form) or EPSILON, rules, STATUSES[variants.statuses[index]]


def alphabetical_codes(grammar):
    folded = {symbol: symbol.casefold().replace('е', 'е0').replace('ё', 'е1')
              for symbol in [*grammar.nonterminals, *grammar.terminals, EPSILON]}
    codes = {value: index.to_bytes(2, 'big') for index, value in enumerate(sorted(set(folded.values())))}
    return {symbol: codes[value] for symbol, value in folded.items()}


def tree_from_rules(grammar, rule_ids):
    root = {'symbol': grammar.start}
    pending = [root]
    for rule_id in rule_ids:
        node = pending.pop()
        rule = grammar.productions[rule_id]
        children = []
        for symbol in rule.rhs:
            child = {'symbol': symbol}
            if symbol not in grammar.by_lhs:
                child['terminal'] = True
            children.append(child)
        node.update(production=rule.id, children=children)
        pending.extend(child for child in reversed(children) if not child.get('terminal'))
    return root


def brute_ambiguity(grammar, max_tokens=None, max_steps=None, max_nodes=None, *, exhaustive=False, should_stop=None):
    for value, low in ((max_tokens, 0), (max_steps, 1), (max_nodes, 1)):
        if value is not None and (type(value) is not int or value < low):
            return {'error': 'Некорректные границы перебора.'}
    length_limit = max_tokens if max_tokens is not None else inf

    minimum = {symbol: inf for symbol in grammar.nonterminals}

    def length(symbols):
        return sum(minimum.get(symbol, 1) for symbol in symbols)

    changed = True
    while changed:
        changed = False
        for rule in grammar.productions:
            size = length(rule.rhs)
            if size < minimum[rule.lhs]:
                minimum[rule.lhs] = size
                changed = True

    rule_lengths = [length(rule.rhs) for rule in grammar.productions]
    terminal_ids = {token: index for index, token in enumerate(grammar.terminals)}
    alphabet = alphabetical_codes(grammar)
    alphabet_keys = []
    shared_keys = {}
    generated = {}
    variants = VariantLog()
    processed = completed = pruned = boundary = 0
    limited = stopped = False
    witness = None
    while processed < len(variants):
        if should_stop and should_stop():
            stopped = True
            break
        index = processed
        history = variant_rules(variants, index)
        form = form_from_rules(grammar, history)
        position = next((i for i, symbol in enumerate(form) if symbol in grammar.by_lhs), None)
        if position is None:
            completed += 1
            key = array('I', (terminal_ids[token] for token in form)).tobytes()
            previous = generated.setdefault(key, index)
            status = 'witness' if previous != index else 'complete'
            if status == 'witness':
                variants.mark(previous, 'witness')
                if witness is None:
                    first = variant_rules(variants, previous)
                    witness = {'tokens': form,
                               'trees': [tree_from_rules(grammar, first), tree_from_rules(grammar, history)],
                               'steps': [len(first), len(history)]}
        elif max_steps is not None and len(history) >= max_steps:
            boundary += 1
            status = 'step_limit'
        elif limited:
            status = 'node_limit'
        else:
            status = 'pruned'
            outside = position + length(form[position + 1:]) if max_tokens is not None else 0
            for rule_id in grammar.by_lhs[form[position]]:
                size = outside + rule_lengths[rule_id]
                if size == inf or size > length_limit:
                    pruned += 1
                    continue
                if max_nodes is not None and len(variants) >= max_nodes:
                    limited = True
                    status = 'node_limit'
                    break
                variants.append(index, rule_id)
                status = 'expanded'
        variants.mark(index, status)
        key = b''.join(alphabet[symbol] for symbol in form) if form else alphabet[EPSILON]
        alphabet_keys.append(shared_keys.setdefault(key, key))
        processed += 1
        if witness and not exhaustive:
            break

    created = len(variants)
    variants.trim(processed)
    result = {
        'ambiguous': witness is not None, 'witness': witness,
        'created': created, 'processed': processed, 'completed': completed,
        'unique_words': len(generated), 'pruned': pruned, 'boundary': boundary,
        'limited': limited, 'stopped': stopped, 'max_tokens': max_tokens,
        'max_steps': max_steps, 'max_nodes': max_nodes, 'variants': variants,
    }
    result['order'] = array('I', sorted(range(processed), key=alphabet_keys.__getitem__))
    return result
