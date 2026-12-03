from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from .models import Objet, Capteur, Actionneur, Mesure, Patient, Medecin

class BootstrapFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            widget = field.widget

            if isinstance(widget, forms.HiddenInput):
                continue

            elif isinstance(widget, forms.CheckboxInput):
                css_class = 'form-check-input'

            elif isinstance(widget, forms.Select):
                css_class = 'form-select'

            else:
                css_class = 'form-control'

            existing_class = widget.attrs.get('class', '')
            widget.attrs['class'] = f'{existing_class} {css_class}'.strip()

            if isinstance(widget, forms.Textarea):
                widget.attrs.setdefault('rows', 4)

    def full_clean(self):
        super().full_clean()

        for name, field in self.fields.items():
            if name in self.errors and not field.widget.is_hidden:
                existing_class = field.widget.attrs.get('class', '')

                if 'is-invalid' not in existing_class.split():
                    field.widget.attrs['class'] = f'{existing_class} is-invalid'.strip()

                field.widget.attrs['aria-invalid'] = 'true'


class ObjetForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Objet
        fields = ['patient', 'nom', 'emplacement', 'description', 'actif']

        labels = {
            'patient': 'Patient associé',
            'nom': "Nom de l'objet",
            'emplacement': 'Emplacement',
            'description': 'Description du dispositif',
            'actif': 'Dispositif actif'
        }

        widgets = {
            'nom': forms.TextInput(attrs={'placeholder': 'Ex. : Dispositif de surveillance'}),
            'emplacement': forms.TextInput(attrs={'placeholder': 'Ex. : Chambre 101'}),
            'description': forms.Textarea(attrs={'placeholder': 'Description du dispositif...'})
        }


class CapteurForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Capteur
        fields = ['objet', 'nom', 'type_mesure', 'seuil_alerte', 'seuil_critique']

        labels = {
            'objet': 'Objet connecté',
            'nom': 'Nom du capteur',
            'type_mesure': 'Type de mesure',
            'seuil_alerte': "Seuil d'alerte",
            'seuil_critique': 'Seuil critique'
        }

        widgets = {
            'nom': forms.TextInput(attrs={'placeholder': 'Ex. : Heart-Rate-Sensor'}),
            'seuil_alerte': forms.NumberInput(attrs={'placeholder': "Valeur du seuil d'alerte"}),
            'seuil_critique': forms.NumberInput(attrs={'placeholder': 'Valeur du seuil critique'})
        }

        help_texts = {
            'seuil_alerte': "Une alerte est générée lorsque la mesure dépasse cette valeur.",
            'seuil_critique': "Le patient devient prioritaire lorsque cette valeur est atteinte ou dépassée."
        }


class ActionneurForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Actionneur
        fields = ['objet', 'nom', 'type_action']

        labels = {
            'objet': 'Objet connecté',
            'nom': "Nom de l'actionneur",
            'type_action': "Type d'action"
        }

        widgets = {
            'nom': forms.TextInput(attrs={'placeholder': 'Ex. : Buzzer'})
        }


class MesureForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Mesure
        fields = ['capteur', 'valeur']

        labels = {
            'capteur': 'Capteur associé',
            'valeur': 'Valeur de la mesure'
        }

        widgets = {
            'valeur': forms.NumberInput(attrs={'placeholder': 'Entrer une valeur'})
        }


class PatientForm(BootstrapFormMixin, forms.ModelForm):
    medecin = forms.ModelChoiceField(queryset=Medecin.objects.all(), required=False, label="Médecin responsable")

    class Meta:
        model = Patient
        fields = ['nom', 'agePatient', 'numTelephone', 'descriptionPatient', 'medecin']

        labels = {
            'nom': 'Nom complet',
            'agePatient': 'Âge',
            'numTelephone': 'Numéro de téléphone',
            'descriptionPatient': 'Description du patient'
        }

        widgets = {
            'nom': forms.TextInput(attrs={'placeholder': 'Ex. : Jean Dupont'}),
            'agePatient': forms.NumberInput(attrs={'placeholder': 'Ex. : 40'}),
            'numTelephone': forms.TextInput(attrs={'placeholder': 'Numéro de téléphone', 'type': 'tel'}),
            'descriptionPatient': forms.Textarea(attrs={'placeholder': 'Informations complémentaires...'})
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        if user and not user.is_superuser:
            self.fields.pop('medecin')

        elif user and user.is_superuser:
            self.fields['medecin'].required = True


class MedecinCreationForm(BootstrapFormMixin, forms.Form):
    nom = forms.CharField(max_length=100, label="Nom complet", widget=forms.TextInput(attrs={'placeholder': 'Nom complet du médecin'}))
    username = forms.CharField(max_length=150, label="Nom d'utilisateur", widget=forms.TextInput(attrs={'placeholder': "Nom d'utilisateur", 'autocomplete': 'username'}))
    password = forms.CharField(label="Mot de passe", widget=forms.PasswordInput(attrs={'placeholder': 'Mot de passe', 'autocomplete': 'new-password'}))
    password_confirmation = forms.CharField(label="Confirmer le mot de passe", widget=forms.PasswordInput(attrs={'placeholder': 'Confirmer le mot de passe', 'autocomplete': 'new-password'}))

    def clean_username(self):
        username = self.cleaned_data['username']

        if User.objects.filter(username=username).exists():
            raise ValidationError("Ce nom d'utilisateur est déjà utilisé.")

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
            self.add_error('password_confirmation', "Les mots de passe ne correspondent pas.")

        return cleaned_data