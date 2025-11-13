from django.core.management.base import BaseCommand
from resume_ai.views import calculate_question_score, get_ai_score

class Command(BaseCommand):
    help = 'Test the improved scoring logic'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Testing improved scoring logic...'))
        
        # Test MCQ scoring
        mcq_question = {
            'type': 'mcq',
            'question': 'What is the capital of France?',
            'options': ['London', 'Berlin', 'Paris', 'Rome'],
            'correct': 'Paris'
        }
        
        # Test correct answer
        score = calculate_question_score(mcq_question, 'Paris', 'mcq', 1)
        self.stdout.write(f'MCQ Correct Answer Score: {score}% (Expected: 100%)')
        
        # Test incorrect answer
        score = calculate_question_score(mcq_question, 'London', 'mcq', 2)
        self.stdout.write(f'MCQ Incorrect Answer Score: {score}% (Expected: 0%)')
        
        # Test case insensitive
        score = calculate_question_score(mcq_question, 'paris', 'mcq', 3)
        self.stdout.write(f'MCQ Case Insensitive Score: {score}% (Expected: 100%)')
        
        # Test MCQ Pseudocode
        code_question = {
            'type': 'mcq_pseudocode',
            'question': 'What will this code output?\nprint("Hello")',
            'options': ['Hello', 'Error', 'Nothing', 'hello'],
            'correct': 'Hello'
        }
        
        score = calculate_question_score(code_question, 'Hello', 'mcq_pseudocode', 4)
        self.stdout.write(f'MCQ Pseudocode Correct Score: {score}% (Expected: 100%)')
        
        # Test empty answer
        score = calculate_question_score(mcq_question, '', 'mcq', 5)
        self.stdout.write(f'Empty Answer Score: {score}% (Expected: 0%)')
        
        # Test typing/voice questions (these use AI, so we'll just check they don't crash)
        typing_question = {
            'type': 'typing',
            'question': 'Explain the concept of object-oriented programming.'
        }
        
        self.stdout.write('Testing typing question scoring...')
        try:
            # This will make an actual AI call, so we'll use a simple answer
            score = calculate_question_score(typing_question, 'OOP is a programming paradigm based on objects and classes.', 'typing', 6)
            self.stdout.write(f'Typing Question Score: {score}% (AI-generated)')
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'AI scoring test failed (expected if no OpenAI key): {e}'))
        
        self.stdout.write(self.style.SUCCESS('Scoring logic tests completed!'))