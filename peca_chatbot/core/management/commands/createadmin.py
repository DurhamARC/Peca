from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.contrib.auth.management.commands.createsuperuser import Command as CreateSuperuserCommand

class Command(BaseCommand):
    help = "Create a superuser and set is_admin=True."

    def add_arguments(self, parser):
        CreateSuperuserCommand().add_arguments(parser)

    def handle(self, *args, **options):
        call_command('createsuperuser', **options)
        username = options.get('username')
        if not username:
            username = input("Username of created superuser: ")
        User = get_user_model()
        user = User.objects.get(**{User.USERNAME_FIELD: username})
        user.is_admin = True
        user.save()
        self.stdout.write(self.style.SUCCESS(f"User '{username}' created with is_admin=True"))
