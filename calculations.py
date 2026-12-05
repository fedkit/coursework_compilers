from algorithms.grammar import parse_grammar, tokenize_input
from algorithms.earley import earley
from algorithms.ll1 import analyze_ll1
from algorithms.lr1 import analyze_lr1


def run_analysis(grammar_text, chain):
    grammar = parse_grammar(grammar_text)
    if isinstance(grammar, str):
        return {'error': grammar}
    ll_steps = []
    lr_steps = []
    ll = analyze_ll1(grammar, steps=ll_steps)
    lr = analyze_lr1(grammar, steps=lr_steps)
    tokens = tokenize_input(chain, grammar)
    parsed = tokens if isinstance(tokens, str) else earley(grammar, tokens)
    error = ''
    if isinstance(parsed, str):
        error = parsed
        parsed = None
    elif not parsed['accepted']:
        error = 'Входная цепочка не выводится из грамматики.'
    elif not parsed['trees']:
        error = 'Цепочка принята, но дерево не удалось построить в пределах вычислительных ограничений.'
    return {'grammar': grammar, 'parse': parsed, 'll': ll, 'lr': lr,
            'll_steps': ll_steps, 'lr_steps': lr_steps, 'error': error}
