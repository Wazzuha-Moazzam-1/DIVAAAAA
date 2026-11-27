from django import forms
from django.forms import inlineformset_factory

from .models import (
    Attempt, Enrollment, Examination, ExaminationQuestion, Question, QuestionChoice,
    UserPreference,
)


class ExaminationForm(forms.ModelForm):
    duration_minutes = forms.IntegerField(
        min_value=10,
        max_value=240,
        widget=forms.NumberInput(attrs={"min": 10, "max": 240, "step": 1}),
        help_text="Enter a whole number from 10 to 240 minutes.",
    )
    total_marks = forms.IntegerField(
        min_value=5,
        widget=forms.NumberInput(attrs={"min": 5, "step": 1}),
        help_text="Enter at least 5 whole marks.",
    )

    class Meta:
        model = Examination
        fields = (
            "title", "instructions", "starts_at", "ends_at", "duration_minutes", "total_marks",
            "randomize_choices", "multiple_select_scheme",
        )
        widgets = {
            "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "instructions": forms.Textarea(attrs={"rows": 6}),
        }


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ("difficulty", "question_type", "prompt", "default_marks")
        widgets = {"prompt": forms.Textarea(attrs={"rows": 5})}

    def save(self, commit=True):
        question = super().save(commit=False)
        # Categories are not part of the streamlined question-bank workflow.
        question.category = question.category or "General"
        if commit:
            question.save()
            self.save_m2m()
        return question


QuestionChoiceFormSet = inlineformset_factory(
    Question, QuestionChoice, fields=("text", "is_correct", "position"), extra=4, can_delete=True,
)


class EnrollmentForm(forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ("candidate",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["candidate"].queryset = self.fields["candidate"].queryset.filter(role="CANDIDATE")


class ExamQuestionAssignmentForm(forms.Form):
    questions = forms.ModelMultipleChoiceField(
        label="Questions to use",
        queryset=Question.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        help_text="Choose the question pool for this examination.",
    )
    randomize_questions = forms.BooleanField(
        required=False,
        label="Randomly choose questions for each candidate",
        help_text="Each draw must add up exactly to the examination's total marks.",
    )

    def __init__(self, *args, examiner, exam, **kwargs):
        super().__init__(*args, **kwargs)
        questions = Question.objects.filter(author=examiner).order_by("difficulty", "id")
        self.fields["questions"].queryset = questions
        self.fields["questions"].label_from_instance = (
            lambda question: f"{question.prompt[:120]} ({question.default_marks} marks, {question.get_difficulty_display()})"
        )
        if not self.is_bound:
            self.initial["questions"] = exam.exam_questions.values_list("question_id", flat=True)
            self.initial["randomize_questions"] = exam.randomize_questions


class GradeForm(forms.Form):
    marks = forms.DecimalField(min_value=0, max_digits=7, decimal_places=2)
    feedback = forms.CharField(required=False, max_length=1000, widget=forms.Textarea(attrs={"rows": 2}))


class AnnouncementForm(forms.Form):
    message = forms.CharField(label="Announcement", max_length=1000, widget=forms.Textarea(attrs={"rows": 3}))


class IncidentForm(forms.Form):
    attempt = forms.ModelChoiceField(queryset=Attempt.objects.none(), required=False, label="Candidate (optional)", empty_label="Whole examination")
    message = forms.CharField(label="Observation", max_length=1000, widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, exam, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["attempt"].queryset = Attempt.objects.filter(examination=exam).select_related("candidate")
        self.fields["attempt"].label_from_instance = lambda a: a.candidate.get_full_name() or a.candidate.username


class WorkspacePreferenceForm(forms.ModelForm):
    class Meta:
        model = UserPreference
        fields = ("font_size", "theme", "palette_position", "density")


class BulkImportForm(forms.Form):
    kind = forms.ChoiceField(choices=(("questions", "Questions"), ("candidates", "Candidates")))
    examination = forms.ModelChoiceField(queryset=Examination.objects.none(), required=False)
    file = forms.FileField(
        help_text="Upload CSV, JSON, PDF, DOC, or DOCX, up to 50 MB. Documents must contain the same CSV or JSON data.",
        widget=forms.ClearableFileInput(attrs={"accept": ".csv,.json,.pdf,.doc,.docx"}),
    )

    def __init__(self, *args, examiner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["examination"].queryset = Examination.objects.filter(examiner=examiner, state=Examination.State.DRAFT)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("kind") == "candidates" and not cleaned.get("examination"):
            self.add_error("examination", "Choose the draft examination to enroll imported candidates into.")
        return cleaned
