from dataclasses import dataclass, field
import re

EPSILON = 'ε'
END = '$'


@dataclass
class Production:
    id: int
    lhs: str
    rhs: list
    line: int = 0

    def rhs_text(self):
        return ' '.join(self.rhs) or EPSILON

    def text(self):
        return f'{self.lhs} → {self.rhs_text()}'


@dataclass
class Grammar:
    start: str
    nonterminals: list
    terminals: list
    productions: list
    by_lhs: dict = field(default_factory=dict)
    duplicates: list = field(default_factory=list)


@dataclass
class Token:
    value: str
    quoted: bool = False


def is_word(character):
    return character.isalpha() or character.isnumeric() or character == '_'


def lex(text):
    tokens = []
    position = 0
    while position < len(text):
        character = text[position]
        if character.isspace():
            position += 1
            continue
        if character in ('"', "'"):
            quote = character
            position += 1
            value = ''
            while position < len(text) and text[position] != quote:
                character = text[position]
                position += 1
                if character == '\\':
                    if position == len(text):
                        return 'Незавершённая escape-последовательность'
                    character = text[position]
                    position += 1
                    character = {'n': '\n', 't': '\t'}.get(character, character)
                value += character
            if position == len(text):
                return 'Не закрыты кавычки терминала'
            if not value:
                return 'Пустой терминал недопустим; используйте ε'
            position += 1
            tokens.append(Token(value, True))
        elif is_word(character):
            begin = position
            while position < len(text) and (is_word(text[position]) or text[position] == "'"):
                position += 1
            tokens.append(Token(text[begin:position]))
        else:
            tokens.append(Token(character))
            position += 1
    return tokens


def is_epsilon(token):
    return not token.quoted and token.value in (EPSILON, 'eps', 'epsilon')


def parse_grammar(text, start=''):
    if not isinstance(text, str) or not isinstance(start, str):
        return 'Грамматика и стартовый символ должны быть строками'
    rows = []
    nonterminals = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        match = re.fullmatch(r"\s*([^\W\d][\w']*)\s*(?:->|→|::=)(.*)", line)
        if not match:
            return f'Строка {number}: ожидается «S → a S b | ε»'
        lhs, rhs = match.groups()
        if lhs in (EPSILON, 'eps', 'epsilon'):
            return f'Строка {number}: имя {lhs} зарезервировано'
        if lhs not in nonterminals:
            nonterminals.append(lhs)
        tokens = lex(rhs)
        if isinstance(tokens, str):
            return tokens
        rows.append((lhs, tokens, number))
    if not rows:
        return 'Введите хотя бы одно правило'

    productions = []
    duplicates = []
    seen = set()
    for lhs, tokens, number in rows:
        alternatives = [[]]
        for token in tokens:
            if token.value == '|' and not token.quoted:
                alternatives.append([])
            else:
                alternatives[-1].append(token)
        for alternative in alternatives:
            if len(alternative) == 1 and is_epsilon(alternative[0]):
                alternative = []
            for token in alternative:
                if is_epsilon(token):
                    return f'Строка {number}: ε должно быть отдельной альтернативой'
                if token.value in (END, EPSILON):
                    return f'Строка {number}: {token.value} зарезервирован'
                if token.quoted and token.value in nonterminals:
                    return f'Строка {number}: терминал «{token.value}» совпадает с нетерминалом'
                if any(character.isspace() for character in token.value):
                    return f'Строка {number}: пробел внутри терминала не поддерживается'
            rhs = [token.value for token in alternative]
            key = (lhs, tuple(rhs))
            if key in seen:
                duplicates.append(f'{lhs} → {" ".join(rhs) or EPSILON}')
                continue
            seen.add(key)
            productions.append(Production(len(productions), lhs, rhs, number))

    start = start.strip() or nonterminals[0]
    if start not in nonterminals:
        return f'Стартовый символ «{start}» не определён слева от стрелки'
    terminals = []
    by_lhs = {symbol: [] for symbol in nonterminals}
    for rule in productions:
        by_lhs[rule.lhs].append(rule.id)
        for symbol in rule.rhs:
            if symbol not in nonterminals and symbol not in terminals:
                terminals.append(symbol)
    return Grammar(start, nonterminals, terminals, productions, by_lhs, duplicates)


def tokenize_input(text, grammar, mode='auto'):
    if mode == 'auto':
        mode = 'chars' if all(len(symbol) == 1 for symbol in grammar.terminals) else 'tokens'
    if mode == 'chars':
        tokens = [character for character in text if not character.isspace()]
    elif mode == 'tokens':
        parts = lex(text)
        if isinstance(parts, str):
            return parts
        tokens = [token.value for token in parts]
    else:
        return 'Неизвестный режим ввода'
    unknown = list(dict.fromkeys(token for token in tokens if token not in grammar.terminals))
    if unknown:
        return 'Неизвестные терминалы: ' + ', '.join(unknown)
    return tokens


def augment(grammar):
    start = grammar.start + "'"
    while start in grammar.nonterminals or start in grammar.terminals:
        start += "'"
    productions = grammar.productions + [Production(len(grammar.productions), start, [grammar.start])]
    return start, productions
