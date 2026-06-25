"""Forms for the accounts app."""

from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Role, User


class RegistrationForm(UserCreationForm):
    """
    Public sign-up form. Always creates a Student/Staff account — officers and
    administrators are promoted later by an admin, so no one can self-elevate.
    """

    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()

    class Meta:
        model = User
        fields = ("first_name", "last_name", "username", "email")

    def save(self, commit=True):
        user = super().save(commit=False)
        # Force the Student/Staff role on every public registration.
        role, _ = Role.objects.get_or_create(name=Role.RoleName.STUDENT_STAFF)
        user.role = role
        if commit:
            user.save()
        return user
