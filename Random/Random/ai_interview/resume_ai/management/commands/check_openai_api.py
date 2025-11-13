from django.core.management.base import BaseCommand
from resume_ai.utils import check_openai_api_setup

class Command(BaseCommand):
    help = 'Check OpenAI API key setup and connectivity.'

    def handle(self, *args, **options):
        is_key_set, api_test_success, error_message = check_openai_api_setup()
        if not is_key_set:
            self.stdout.write(self.style.ERROR('API key not set.'))
        elif not api_test_success:
            self.stdout.write(self.style.ERROR('API call failed.'))
        else:
            self.stdout.write(self.style.SUCCESS('API setup is correct and test call succeeded.'))
        self.stdout.write(error_message)
