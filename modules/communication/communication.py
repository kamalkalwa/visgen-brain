# communication.py
from transformers import pipeline, Conversation

class CommunicationModule:
    def __init__(self):
        self.text_generator = pipeline('text-generation', model='gpt2')
        self.dialogue_manager = Conversation()

    def generate_text(self, prompt):
        generated_text = self.text_generator(prompt, max_length=100, num_return_sequences=1)[0]['generated_text']
        return generated_text

    def generate_response(self, dialogue_context):
        self.dialogue_manager.add_user_input(dialogue_context)
        response = self.dialogue_manager.generate_response(dialogue_context)
        self.dialogue_manager.add_ai_response(response)
        return response

    def customize_persona(self, persona_attributes):
        self.dialogue_manager.set_persona(persona_attributes)