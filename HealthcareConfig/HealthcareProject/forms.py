from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from .models import Objet, Capteur, Actionneur, Mesure, Patient, Medecin

class ObjetForm(forms.ModelForm):
    class Meta:
        model = Objet
        fields = ['patient', 'nom', 'emplacement', 'description', 'actif']


class CapteurForm(forms.ModelForm):
    class Meta:
        model = Capteur
        fields = ['objet', 'nom', 'type_mesure', 'seuil_alerte']


class ActionneurForm(forms.ModelForm):
    class Meta:
        model = Actionneur
        fields = ['objet', 'nom', 'type_action']


class MesureForm(forms.ModelForm):
    class Meta:
        model = Mesure
        fields = ['capteur', 'valeur']


class PatientForm(forms.ModelForm):
    medecin = forms.ModelChoiceField(
        queryset=Medecin.objects.all(),
        required=False,
        label="Médecin responsable"
    )

    class Meta:
        model = Patient
        fields = [
            'nom',
            'agePatient',
            'numTelephone',
            'descriptionPatient',
            'medecin'
        ]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        if user and not user.is_superuser:
            # A doctor cannot choose or change the responsible doctor.
            self.fields.pop('medecin')


class MedecinCreationForm(forms.Form):

    nom = forms.CharField(
        max_length=100,
        label="Nom complet"
    )

    username = forms.CharField(
        max_length=150,
        label="Nom d'utilisateur"
    )

    password = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput
    )

    password_confirmation = forms.CharField(
        label="Confirmer le mot de passe",
        widget=forms.PasswordInput
    )

    def clean_username(self):
        username = self.cleaned_data['username']

        if User.objects.filter(username=username).exists():
            raise ValidationError(
                "Ce nom d'utilisateur est déjà utilisé."
            )

        return username

    def clean_password(self):
        password = self.cleaned_data['password']

        from django.contrib.auth.password_validation import validate_password
        validate_password(password)

        return password

    def clean(self):
        cleaned_data = super().clean()

        password = cleaned_data.get('password')
        confirmation = cleaned_data.get('password_confirmation')

        if password and confirmation and password != confirmation:
            self.add_error(
                'password_confirmation',
                "Les mots de passe ne correspondent pas."
            )

        return cleaned_data
