from collections import defaultdict
from dataclasses import dataclass, field

from .grammar import augment
from .trees import TreeExtractor


@dataclass
class EarleyItem:
    id: int
    rule: int
    dot: int
    start: int
    end: int
    families: list = field(default_factory=list)


class EarleyParser:
    def __init__(self, grammar):
        self.grammar = grammar
        _, self.productions = augment(grammar)
        self.start_rule = len(self.productions) - 1

    def add_item(self, end, rule, dot, start, link=None):
        key = (rule, dot, start)
        item = self.index[end].get(key)
        if item is None:
            item = EarleyItem(len(self.items), rule, dot, start, end)
            self.items.append(item)
            self.index[end][key] = item
            self.columns[end].append(item)
        if link is not None and link not in item.families:
            item.families.append(link)

    def advance(self, waiting, completed, position):
        link = {'previous': waiting.id, 'child': completed.id}
        self.add_item(position, waiting.rule, waiting.dot + 1, waiting.start, link)

    def predict(self, item, position, nonterminal):
        waiting = self.waiting[position][nonterminal]
        if not waiting:
            for rule in self.grammar.by_lhs[nonterminal]:
                self.add_item(position, rule, 0, position)
        waiting.append(item)
        for completed in self.empty[position].get(nonterminal, ()):
            self.advance(item, completed, position)

    def scan(self, item, position, terminal):
        if position >= len(self.tokens) or self.tokens[position] != terminal:
            return
        leaf = {'symbol': terminal, 'start': position, 'end': position + 1, 'terminal': True}
        link = {'previous': item.id, 'terminal': leaf}
        self.add_item(position + 1, item.rule, item.dot + 1, item.start, link)

    def complete(self, item, position):
        lhs = self.productions[item.rule].lhs
        if item.start == position:
            self.empty[position][lhs].append(item)
        for waiting in self.waiting[item.start].get(lhs, ()):
            self.advance(waiting, item, position)

    def process_column(self, position):
        index = 0
        while index < len(self.columns[position]):
            item = self.columns[position][index]
            index += 1
            rule = self.productions[item.rule]
            if item.dot == len(rule.rhs):
                self.complete(item, position)
            elif rule.rhs[item.dot] in self.grammar.by_lhs:
                self.predict(item, position, rule.rhs[item.dot])
            else:
                self.scan(item, position, rule.rhs[item.dot])

    def parse(self, tokens):
        self.tokens = tokens
        self.columns = [[] for _ in range(len(tokens) + 1)]
        self.index = [{} for _ in self.columns]
        self.waiting = [defaultdict(list) for _ in self.columns]
        self.empty = [defaultdict(list) for _ in self.columns]
        self.items = []
        self.add_item(0, self.start_rule, 0, 0)
        for position in range(len(self.columns)):
            self.process_column(position)
        return self.make_result()

    def make_result(self):
        root = self.index[-1].get((self.start_rule, 1, 0))
        extractor = TreeExtractor(
            self.items, self.productions, root.id if root else None,
        )
        extracted = extractor.extract()
        return {
            'accepted': root is not None,
            'tokens': self.tokens,
            'items': self.items,
            'trees': [tree['children'][0] for tree in extracted['trees']],
            'tree_truncated': extracted['truncated'],
        }


def earley(grammar, tokens):
    return EarleyParser(grammar).parse(tokens)
