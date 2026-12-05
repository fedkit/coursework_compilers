from dataclasses import dataclass

from .grammar import END, augment
from .ll1 import first_sequence, make_first_sets


def action_text(action, productions):
    if action == 'acc':
        return 'accept'
    if action.startswith('s'):
        return f'shift {action[1:]}'
    return f'reduce {productions[int(action[1:]) - 1].text()}'


@dataclass(frozen=True)
class LRItem:
    rule: int
    dot: int
    lookahead: str


class LR1Maker:
    def __init__(self, grammar):
        self.grammar = grammar
        start, self.productions = augment(grammar)
        self.start_rule = len(self.productions) - 1
        self.nonterminals = set(grammar.nonterminals) | {start}
        self.first = make_first_sets(grammar)
        self.states = []
        self.transitions = []
        self.state_index = {}

    def closure(self, seeds):
        items = list(dict.fromkeys(seeds))
        seen = set(items)
        index = 0
        while index < len(items):
            item = items[index]
            index += 1
            rule = self.productions[item.rule]
            if item.dot == len(rule.rhs):
                continue
            alternatives = self.grammar.by_lhs.get(rule.rhs[item.dot])
            if alternatives is None:
                continue
            tail = rule.rhs[item.dot + 1:] + [item.lookahead]
            lookaheads = sorted(first_sequence(tail, self.first))
            for rule_id in alternatives:
                for terminal in lookaheads:
                    added = LRItem(rule_id, 0, terminal)
                    if added not in seen:
                        seen.add(added)
                        items.append(added)
        return items

    def goto(self, items, symbol):
        seeds = []
        for item in items:
            rhs = self.productions[item.rule].rhs
            if item.dot < len(rhs) and rhs[item.dot] == symbol:
                seeds.append(LRItem(item.rule, item.dot + 1, item.lookahead))
        return self.closure(seeds)

    def add_state(self, items):
        key = frozenset(items)
        if key in self.state_index:
            return self.state_index[key]
        index = len(self.states)
        self.states.append(items)
        self.transitions.append({})
        self.state_index[key] = index
        return index

    def make_states(self, steps=None):
        self.add_state(self.closure([LRItem(self.start_rule, 0, END)]))
        if steps is not None:
            rule = self.productions[self.start_rule]
            steps.append((f'I0 = closure({{[{rule.lhs} → • {self.grammar.start}, {END}]}})', [],
                          {'state': 0, 'item': 0, 'visible': 1}))
        state = 0
        while state < len(self.states):
            symbols = []
            for item in self.states[state]:
                rhs = self.productions[item.rule].rhs
                if item.dot < len(rhs) and rhs[item.dot] not in symbols:
                    symbols.append(rhs[item.dot])
            for symbol in symbols:
                target = self.add_state(self.goto(self.states[state], symbol))
                self.transitions[state][symbol] = target
                if steps is not None:
                    steps.append((f'GOTO(I{state}, {symbol}) = I{target}', [],
                                  {'state': state, 'symbol': symbol, 'target': target, 'visible': len(self.states)}))
            state += 1

    def put_action(self, row, terminal, value, steps, state, **context):
        actions = row.setdefault(terminal, [])
        if value not in actions:
            actions.append(value)
            if steps is not None:
                cell = action_text(value, self.productions)
                steps.append(('', [('action', str(state), terminal, [cell])],
                              {'state': state, **context}))

    def make_tables(self, steps=None):
        action = []
        goto = []
        conflicts = []
        for state, items in enumerate(self.states):
            action.append({})
            goto.append({})
            for symbol, target in self.transitions[state].items():
                if symbol in self.nonterminals:
                    goto[state][symbol] = target
                    if steps is not None:
                        steps.append(('', [('goto', str(state), symbol, [str(target)])],
                                      {'state': state, 'symbol': symbol, 'target': target}))
                else:
                    self.put_action(action[state], symbol, f's{target}', steps, state,
                                    symbol=symbol, target=target)
            for item_index, item in enumerate(items):
                if item.dot != len(self.productions[item.rule].rhs):
                    continue
                if item.rule == self.start_rule and item.lookahead == END:
                    self.put_action(action[state], END, 'acc', steps, state, item=item_index)
                else:
                    self.put_action(action[state], item.lookahead, f'r{item.rule + 1}', steps, state,
                                    item=item_index)
            for terminal, actions in action[state].items():
                if len(actions) <= 1:
                    continue
                kind = 'reduce/reduce'
                if any(value.startswith('s') for value in actions):
                    kind = 'shift/reduce'
                elif 'acc' in actions:
                    kind = 'accept/reduce'
                conflicts.append({'state': state, 'terminal': terminal, 'actions': actions, 'type': kind})
        return {'action': action, 'goto': goto, 'conflicts': conflicts}

    def make_all(self, steps=None):
        self.make_states(steps)
        tables = self.make_tables(steps)
        return {
            'is_lr1': not tables['conflicts'],
            'states': self.states,
            'transitions': self.transitions,
            **tables,
            'productions': self.productions,
        }


def analyze_lr1(grammar, steps=None):
    return LR1Maker(grammar).make_all(steps)
