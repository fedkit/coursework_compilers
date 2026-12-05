from functools import lru_cache
import json
import shutil
import subprocess

def tree_to_dot(tree):
    lines = [
        'digraph ParseTree {',
        'graph [bgcolor="transparent", ordering=out];',
        'node [shape=box, style="rounded,filled", fillcolor="#f1eaff", color="#876bc3", fontcolor="#362364", fontname="DejaVu Sans", fontsize=14];',
        'edge [color="#786798", arrowsize=0.55];',
    ]
    next_id = 0

    def visit(node):
        nonlocal next_id
        node_id = f'n{next_id}'
        next_id += 1
        attributes = ''
        if node.get('pending'):
            attributes = ', style="rounded,filled,dashed", fillcolor="#fff3d6", class="pending"'
        elif node.get('terminal'):
            attributes = ', fillcolor="#e1f1e8", color="#56826b"'
        lines.append(f'{node_id} [label={json.dumps(node["symbol"], ensure_ascii=False)}{attributes}];')
        if not node.get('terminal') and not node.get('pending'):
            children = node['children'] or [{'symbol': 'ε', 'terminal': True}]
            for child in children:
                child_id = visit(child)
                lines.append(f'{node_id} -> {child_id};')
        return node_id

    visit(tree)
    lines.append('}')
    return '\n'.join(lines)


@lru_cache(maxsize=128)
def render_svg(dot):
    executable = shutil.which('dot')
    if executable is None:
        return '', 'Graphviz не найден.'
    try:
        result = subprocess.run(
            [executable, '-Tsvg'], input=dot, text=True,
            capture_output=True, check=False,
        )
    except OSError:
        return '', 'Graphviz не смог построить дерево.'
    if result.returncode or '<svg' not in result.stdout:
        return '', 'Graphviz не смог построить дерево.'
    return result.stdout[result.stdout.index('<svg'):], ''


def tree_svg(tree):
    svg, error = render_svg(tree_to_dot(tree))
    return svg.replace('<svg ', '<svg role="img" aria-label="Дерево разбора" ', 1), error
