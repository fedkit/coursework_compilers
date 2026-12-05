from socketserver import ThreadingMixIn
import secrets
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from flask import Flask, abort, render_template, request, session, url_for

from algorithms.ambiguity import brute_ambiguity
from algorithms.lr1 import action_text
from calculations import run_analysis
from presentation import lr_items, tree_frame, variant_view
from study import Study


app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config['MAX_FORM_MEMORY_SIZE'] = None
app.jinja_env.filters['symbols'] = lambda values: ', '.join(sorted(values)) or '∅'
app.jinja_env.filters['action_text'] = action_text
app.jinja_env.filters['rhs_for'] = lambda rule_id, productions: productions[rule_id].rhs_text()
app.jinja_env.filters['rule_for'] = lambda rule_id, productions: productions[rule_id].text()
app.jinja_env.filters['lr_items'] = lr_items
studies = {}
AMBIGUITY_FIELDS = (
    ('max_tokens', 'Предел длины цепочки', 0),
    ('max_steps', 'Предел шагов вывода', 1),
    ('max_nodes', 'Предел вариантов', 1),
)


def current_study():
    key = session.get('study_id')
    if key not in studies:
        key = secrets.token_hex(16)
        session['study_id'] = key
        studies[key] = Study()
    return studies[key]


def ambiguity_summary(study):
    result = study.ambiguity
    if result is None:
        return None
    return {'total': result['processed'], 'ambiguous': result['ambiguous'],
            'stopped': result['stopped'], 'limited': result['limited'],
            'url': url_for('ambiguity_variants', run_id=study.run_id, search_id=study.search_id)}


@app.route('/', methods=['GET', 'POST'])
def index():
    study = current_study()
    error = ''
    if request.method == 'POST':
        study.stop_search.set()
        study = Study(grammar=request.form.get('grammar', ''), input=request.form.get('input', ''))
        studies[session['study_id']] = study
        analysis = run_analysis(study.grammar, study.input)
        error = analysis['error']
        if 'grammar' in analysis:
            study.analysis = analysis
            study.run_id = secrets.token_urlsafe(12)

    frame = None
    trees = []
    if study.analysis and study.analysis['parse']:
        trees = study.analysis['parse']['trees']
        if trees:
            frame = tree_frame(study, 0)
            if 'error' in frame:
                error = error or frame['error']
                frame = None
    view = {'study': study, 'analysis': study.analysis, 'frame': frame, 'trees': trees, 'error': error,
            'ambiguity': ambiguity_summary(study), 'ambiguity_fields': AMBIGUITY_FIELDS}
    if request.headers.get('X-Analysis-Fragment') == '1':
        return {'html': render_template('results.html', **view), 'error': error}
    return render_template('index.html', **view)


def study_for_run(run_id):
    study = studies.get(session.get('study_id'))
    if study is None or study.run_id != run_id or study.analysis is None:
        abort(404)
    return study


@app.get('/tree/<run_id>/<int:index>')
def tree_step(run_id, index):
    study = study_for_run(run_id)
    parsed = study.analysis['parse']
    if not parsed or index >= len(parsed['trees']):
        abort(404)
    step = request.args.get('step', type=int)
    if 'step' in request.args and step is None:
        abort(404)
    frame = tree_frame(study, index, step)
    if frame is None:
        abort(404)
    return frame, 422 if 'error' in frame else 200


@app.post('/ambiguity/<run_id>')
def ambiguity_search(run_id):
    study = study_for_run(run_id)
    limits = {}
    for name, label, minimum in AMBIGUITY_FIELDS:
        value = request.form.get(name, type=int)
        if value is None and request.form.get(name, '').strip():
            return {'error': f'«{label}» должно быть целым числом.'}, 422
        if value is not None and value < minimum:
            return {'error': f'«{label}» должно быть не меньше {minimum}.'}, 422
        limits[name] = value
    if not study.search_lock.acquire(blocking=False):
        return {'error': 'Перебор уже запущен.'}, 422
    try:
        study.ambiguity = brute_ambiguity(study.analysis['grammar'], **limits, exhaustive=True,
                                          should_stop=study.stop_search.is_set)
        study.search_id = secrets.token_urlsafe(12)
        return ambiguity_summary(study)
    finally:
        study.stop_search.clear()
        study.search_lock.release()


@app.post('/ambiguity/<run_id>/stop')
def stop_ambiguity(run_id):
    study = study_for_run(run_id)
    if study.search_lock.locked():
        study.stop_search.set()
    return '', 204


@app.get('/ambiguity/<run_id>/<search_id>/variants')
def ambiguity_variants(run_id, search_id):
    study = study_for_run(run_id)
    if study.search_id != search_id or study.ambiguity is None:
        abort(404)

    total = study.ambiguity['processed']
    if 'variant' in request.args:
        number = request.args.get('variant', type=int)
        if number is None or not 1 <= number <= total:
            abort(404)
        return variant_view(study, number - 1, detailed=True)

    offset = request.args.get('offset', 0, type=int)
    if not 0 <= offset < total:
        abort(404)
    end = min(offset + 100, total)
    return {'offset': offset, 'variants': [variant_view(study, index) for index in range(offset, end)]}


@app.after_request
def headers(response):
    response.headers['Cache-Control'] = 'no-cache'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        return None


class WebServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def main():
    with make_server('127.0.0.1', 8080, app, server_class=WebServer, handler_class=QuietHandler) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == '__main__':
    main()
