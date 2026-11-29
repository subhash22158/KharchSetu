from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password

from .models import UserProfile
from .utils import normalize_email, normalize_mobile, validate_profile_image


# ============================================================
# SIGNUP FORM
# ============================================================

class SignupForm(forms.Form):

    full_name = forms.CharField(
        max_length=100,
        label="Full Name"
    )

    age = forms.IntegerField(
        min_value=1,
        max_value=120,
        label="Age"
    )

    email = forms.EmailField(
        label="Email"
    )

    mobile = forms.CharField(
        max_length=15,
        min_length=10,
        label="Mobile Number"
    )

    username = forms.CharField(
        max_length=150,
        label="Username"
    )

    profile_photo = forms.ImageField(
        label="Profile Image (optional)",
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"})
    )

    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput
    )

    confirm_password = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput
    )

    def clean_username(self):
        username = self.cleaned_data["username"].strip()

        # Case-insensitive username check
        if User.objects.filter(
            username__iexact=username
        ).exists():

            raise forms.ValidationError(
                "This username already exists."
            )

        return username

    def clean_email(self):
        email = normalize_email(self.cleaned_data["email"])

        # Case-insensitive email check
        if User.objects.filter(
            email__iexact=email
        ).exists():

            raise forms.ValidationError(
                "This email is already registered."
            )

        return email

    def clean_mobile(self):
        mobile = self.cleaned_data["mobile"].strip()

        if not mobile.isdigit():
            raise forms.ValidationError(
                "Mobile number must contain only numbers."
            )

        normalized = normalize_mobile(mobile)
        if len(normalized) < 10:
            raise forms.ValidationError("Please enter a valid mobile number.")
        if UserProfile.objects.filter(mobile_normalized=normalized).exists():
            raise forms.ValidationError("This mobile number is already registered.")

        return mobile

    def clean_profile_photo(self):
        photo = self.cleaned_data.get("profile_photo")
        if photo:
            validate_profile_image(photo)
        return photo

    def clean(self):
        cleaned_data = super().clean()

        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get(
            "confirm_password"
        )

        if password and confirm_password:

            if password != confirm_password:

                raise forms.ValidationError(
                    "Passwords do not match."
                )

        if password:
            candidate = User(
                username=cleaned_data.get("username", ""),
                email=cleaned_data.get("email", ""),
            )
            try:
                validate_password(password, user=candidate)
            except forms.ValidationError as exc:
                self.add_error("password", exc)

        return cleaned_data


# ============================================================
# PROFILE SETTINGS FORM
# ============================================================

class ProfileSettingsForm(forms.ModelForm):

    username = forms.CharField(
        max_length=150,
        label="Username"
    )

    email = forms.EmailField(
        label="Email",
        disabled=True
    )

    class Meta:

        model = UserProfile

        fields = [
            "full_name",
            "age",
            "mobile",
            "profile_photo",
        ]

        widgets = {

            "full_name": forms.TextInput(
                attrs={
                    "placeholder": "Enter your full name",
                    "autocomplete": "name"
                }
            ),

            "age": forms.NumberInput(
                attrs={
                    "placeholder": "Enter your age",
                    "min": "1",
                    "max": "120"
                }
            ),

            "mobile": forms.TextInput(
                attrs={
                    "placeholder": "Enter mobile number",
                    "maxlength": "15",
                    "inputmode": "numeric"
                }
            ),

            "profile_photo": forms.ClearableFileInput(
                attrs={
                    "accept": "image/*"
                }
            ),
        }

    def __init__(
        self,
        *args,
        user=None,
        **kwargs
    ):

        super().__init__(*args, **kwargs)

        self.user = user

        # Existing username and email
        if user:

            self.fields["username"].initial = (
                user.username
            )

            self.fields["email"].initial = (
                user.email
            )

    def clean_username(self):

        username = self.cleaned_data[
            "username"
        ].strip()

        if not username:

            raise forms.ValidationError(
                "Username cannot be empty."
            )

        if self.user:

            # Exclude current user's own username
            existing_user = User.objects.filter(
                username__iexact=username
            ).exclude(
                pk=self.user.pk
            ).first()

            if existing_user:

                raise forms.ValidationError(
                    "This username already exists."
                )

        return username

    def clean_mobile(self):

        mobile = self.cleaned_data[
            "mobile"
        ].strip()

        if not mobile.isdigit():

            raise forms.ValidationError(
                "Mobile number must contain only numbers."
            )

        if len(mobile) < 10:

            raise forms.ValidationError(
                "Please enter a valid mobile number."
            )

        normalized = normalize_mobile(mobile)
        clash = UserProfile.objects.filter(mobile_normalized=normalized)
        if self.instance and self.instance.pk:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError("This mobile number is already registered to another account.")

        return mobile

    def clean_profile_photo(self):

        photo = self.cleaned_data.get("profile_photo")

        # Only validate a newly uploaded file (not an existing stored one / a clear request).
        if photo and hasattr(photo, "content_type"):
            validate_profile_image(photo)

        return photo


# ============================================================
# CHANGE PASSWORD FORM
# ============================================================

class ChangePasswordForm(forms.Form):

    current_password = forms.CharField(
        label="Current Password",
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Enter current password",
                "autocomplete": "current-password"
            }
        )
    )

    new_password = forms.CharField(
        label="New Password",
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Enter new password",
                "autocomplete": "new-password"
            }
        ),
        validators=[validate_password]
    )

    confirm_new_password = forms.CharField(
        label="Confirm New Password",
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Confirm new password",
                "autocomplete": "new-password"
            }
        )
    )

    def __init__(
        self,
        *args,
        user=None,
        **kwargs
    ):

        super().__init__(*args, **kwargs)

        self.user = user

    def clean_current_password(self):

        current_password = self.cleaned_data.get(
            "current_password"
        )

        if self.user:

            if not self.user.check_password(
                current_password
            ):

                raise forms.ValidationError(
                    "Current password is incorrect."
                )

        return current_password

    def clean(self):

        cleaned_data = super().clean()

        new_password = cleaned_data.get(
            "new_password"
        )

        confirm_new_password = cleaned_data.get(
            "confirm_new_password"
        )

        if (
            new_password
            and confirm_new_password
        ):

            if new_password != confirm_new_password:

                raise forms.ValidationError(
                    "New passwords do not match."
                )

        return cleaned_data