from django import forms
from django.contrib.auth.forms import AuthenticationForm
from .models import Agent, Personality


# Available LLM API choices for the Agent form
LLM_API_CHOICES = [
    ("openai", "OpenAI"),
]


class LoginForm(AuthenticationForm):
    """Authentication form with Bootstrap styling."""
    username = forms.CharField(
        widget=forms.TextInput(attrs={"class": "form-control"})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "form-control"})
    )


class PersonalityForm(forms.ModelForm):
    class Meta:
        model = Personality
        fields = ["name", "prompt", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "prompt": forms.Textarea(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class AgentForm(forms.ModelForm):
    # Limit llm_api choices and use Bootstrap select styling
    llm_api = forms.ChoiceField(
        choices=LLM_API_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = Agent
        fields = ["name", "description", "prompt", "llm_api"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control"}),
            "prompt": forms.Textarea(attrs={"class": "form-control"}),
        }
