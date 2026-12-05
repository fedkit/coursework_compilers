from dataclasses import dataclass, field
from threading import Event, Lock

from algorithms.trees import derivation_steps


@dataclass
class Study:
    grammar: str = 'E -> E + T | T\nT -> T * F | F\nF -> ( E ) | id'
    input: str = 'id + id * id'
    analysis: dict | None = None
    run_id: str = ''
    ambiguity: dict | None = None
    search_id: str = ''
    stop_search: Event = field(default_factory=Event)
    search_lock: Lock = field(default_factory=Lock)
    cached_tree: tuple = (-1, ())

    def get_steps(self, index):
        cached_index, cached_steps = self.cached_tree
        if cached_index == index:
            return cached_steps
        trees = self.analysis['parse']['trees']
        steps = derivation_steps(trees[index], self.analysis['grammar'])
        self.cached_tree = index, steps
        return steps
