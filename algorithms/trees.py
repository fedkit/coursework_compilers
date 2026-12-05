import json


def tree_yield(tree):
    if tree.get('terminal'):
        return [tree['symbol']]
    return [symbol for child in tree['children'] for symbol in tree_yield(child)]


def tree_frontier(tree):
    if tree.get('terminal') or tree.get('pending'):
        return [tree['symbol']]
    return [symbol for child in tree['children'] for symbol in tree_frontier(child)]


def replace_node(tree, path, replacement):
    if not path:
        return replacement
    index, *rest = path
    children = list(tree['children'])
    children[index] = replace_node(children[index], rest, replacement)
    return dict(tree, children=children)


def derivation_steps(tree, grammar):
    steps = []
    partial = {'symbol': tree['symbol'], 'pending': True}

    def visit(node, path):
        nonlocal partial
        if node.get('terminal'):
            return
        children = []
        for child in node['children']:
            children.append(child if child.get('terminal') else {'symbol': child['symbol'], 'pending': True})
        replacement = {'symbol': node['symbol'], 'production': node['production'], 'children': children}
        partial = replace_node(partial, path, replacement)
        steps.append({
            'production': node['production'],
            'form': tree_frontier(partial),
            'tree': partial,
            'rule': grammar.productions[node['production']].text(),
        })
        for index, child in enumerate(node['children']):
            visit(child, path + (index,))

    visit(tree, ())
    return steps


class TreeExtractor:
    def __init__(self, items, productions, root):
        self.items = items
        self.productions = productions
        self.root = root
        self.truncated = False
        self.prefix_cache = {}
        self.tree_cache = {}

    def tree(self, item_id, ancestors):
        if item_id in ancestors:
            self.truncated = True
            return []
        item = self.items[item_id]
        ancestors = frozenset(parent for parent in ancestors
                              if self.items[parent].start == item.start and self.items[parent].end == item.end)
        key = (item_id, ancestors)
        if key not in self.tree_cache:
            rule = self.productions[item.rule]
            self.tree_cache[key] = [
                {'symbol': rule.lhs, 'production': rule.id,
                 'start': item.start, 'end': item.end, 'children': children}
                for children in self.prefix(item_id, ancestors | {item_id})
            ]
        return self.tree_cache[key]

    def prefix(self, item_id, ancestors):
        item = self.items[item_id]
        if item.dot == 0:
            return [[]]
        key = (item_id, ancestors)
        if key not in self.prefix_cache:
            variants = {}
            for family in item.families:
                prefixes = self.prefix(family['previous'], ancestors)
                children = [family['terminal']] if 'terminal' in family else self.tree(family['child'], ancestors)
                for prefix in prefixes:
                    for child in children:
                        variant = prefix + [child]
                        variants[json.dumps(variant, ensure_ascii=False)] = variant
            self.prefix_cache[key] = list(variants.values())
        return self.prefix_cache[key]

    def extract(self):
        trees = [] if self.root is None else self.tree(self.root, frozenset())
        return {'trees': trees, 'truncated': self.truncated}
