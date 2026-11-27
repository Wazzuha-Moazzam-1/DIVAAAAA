import logging

from django.contrib import messages
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError
from django.shortcuts import redirect, render

from examinations.permissions import role_required

from .forms import ProfilePhotoForm, RoleAuthenticationForm
from .models import User


logger = logging.getLogger(__name__)


class SafeLoginView(LoginView):
    """Authenticate normally and degrade safely during a database outage."""

    authentication_form = RoleAuthenticationForm

    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except DatabaseError:
            logger.exception(
                "Sign-in could not access authentication storage; request_id=%s",
                getattr(request, "request_id", "unavailable"),
            )
            form = self.get_form_class()(request=request)
            context = self.get_context_data(form=form)
            context["sign_in_error"] = (
                "Sign-in is temporarily unavailable. Please wait a moment and try again."
            )
            return self.render_to_response(context, status=503)


def dashboard_redirect(request):
    """Show the public product story, or send signed-in users to their workspace."""
    if not request.user.is_authenticated:
        return render(request, "accounts/landing.html", {"form": RoleAuthenticationForm()})
    if request.user.is_administrator:
        return redirect("admin:index")
    if request.user.is_examiner:
        return redirect("examinations:exam-list")
    if request.user.is_candidate:
        return redirect("examinations:candidate-dashboard")
    raise PermissionDenied("Your account role is not configured for a workspace.")


@role_required(User.Role.CANDIDATE)
def profile_photo(request):
    form = ProfilePhotoForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your private reference photo was updated.")
        return redirect("accounts:profile-photo")
    return render(request, "accounts/profile_photo.html", {"form": form})
