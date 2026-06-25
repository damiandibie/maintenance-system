"""Forms for the servicedesk app."""

from django import forms

from accounts.models import Role, User
from .models import RequestCategory, ServiceRequest


class ServiceRequestForm(forms.ModelForm):
    """What a student/staff member fills in to report a fault.

    Priority and status are deliberately NOT here — those are set by staff once
    the request is triaged, so a submitter can't mark their own job 'high'.
    """

    class Meta:
        model = ServiceRequest
        fields = ["title", "category", "location", "description"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "e.g. Broken socket in Room 204"}),
            "location": forms.TextInput(attrs={"placeholder": "e.g. Hostel B, Room 204"}),
            "description": forms.Textarea(attrs={"rows": 5, "placeholder": "Describe the fault and anything that helps locate it."}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = RequestCategory.objects.filter(is_active=True)
        self.fields["category"].empty_label = "Choose a category"
        self.fields["title"].label = "What's the problem?"

    def clean_description(self):
        text = self.cleaned_data["description"].strip()
        if len(text) < 10:
            raise forms.ValidationError("Please add a little more detail (at least 10 characters).")
        return text


class AssignForm(forms.Form):
    """Admin assigns a request to a maintenance officer (with optional triage)."""

    officer = forms.ModelChoiceField(
        queryset=User.objects.none(),
        empty_label="Choose an officer",
        label="Assign to officer",
    )
    priority = forms.ChoiceField(
        choices=ServiceRequest.Priority.choices,
        label="Priority",
        required=False,
    )
    note = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Optional note for the officer."}),
        required=False,
        label="Note",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only real maintenance officers can be assigned work.
        self.fields["officer"].queryset = User.objects.filter(
            role__name=Role.RoleName.MAINTENANCE_OFFICER
        )
