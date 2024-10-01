# reasoning.py
import rdflib

class ReasoningModule:
    def __init__(self):
        self.rules = []
        self.knowledge_graph = rdflib.Graph()

    def add_rule(self, rule):
        self.rules.append(rule)

    def add_knowledge(self, triple):
        self.knowledge_graph.add(triple)

    def reason(self, query):
        results = []
        for rule in self.rules:
            if rule.match(query):
                results.extend(rule.apply(query))
        results.extend(self.knowledge_graph.query(query))
        return results