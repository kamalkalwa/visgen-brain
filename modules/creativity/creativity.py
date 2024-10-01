# creativity_module.py
import random

class CreativityModule:
    def __init__(self, knowledge_base):
        self.knowledge_base = knowledge_base

    def generate_novel_idea(self, topic):
        # Retrieve relevant knowledge from the knowledge base
        related_concepts = self.knowledge_base.get_related_concepts(topic)

        # Randomly combine or mutate related concepts to generate a novel idea
        novel_idea = random.choice(related_concepts) + " + " + random.choice(related_concepts)
        return novel_idea

    def explore_alternative_solutions(self, problem):
        # Generate multiple alternative solutions to a given problem
        # by combining or modifying existing solutions from the knowledge base
        alternative_solutions = []
        existing_solutions = self.knowledge_base.get_solutions(problem)

        for solution in existing_solutions:
            modified_solution = solution + " with a twist"
            alternative_solutions.append(modified_solution)

        return alternative_solutions