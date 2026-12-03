from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet
from rest_framework.response import Response

from django.utils import timezone
from .services import MESURE_MAX_AGE_SECONDS
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.paginator import Paginator
from django.db.models.deletion import ProtectedError
from django.db.models import Count
from django.db import transaction
from django.http import Http404

from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_POST

from .forms import ObjetForm, CapteurForm, ActionneurForm, MesureForm, PatientForm, MedecinCreationForm
from .models import Objet, Capteur, Actionneur, Mesure, Commande, Patient, Medecin
from .services import commander, get_monitoring_data

def admin_required(user):
    return user.is_authenticated and user.is_superuser

CATALOGUE = {
    'objets': (Objet, ObjetForm, 'Objets intelligents'),
    'capteurs': (Capteur, CapteurForm, 'Capteurs'),
    'actionneurs': (Actionneur, ActionneurForm, 'Actionneurs'),
    'patients': (Patient, PatientForm, 'Patients'),
}


def donnees_accessibles(model, utilisateur):
    """
    Retourne uniquement les données accessibles à l'utilisateur.
    Un superutilisateur peut tout consulter.
    Un médecin ne voit que les données de ses patients.
    """

    if utilisateur.is_superuser:
        return model.objects.all()

    filtres = {
        Patient: {
            'medecin__utilisateur': utilisateur
        },
        Objet: {
            'patient__medecin__utilisateur': utilisateur
        },
        Capteur: {
            'objet__patient__medecin__utilisateur': utilisateur
        },
        Actionneur: {
            'objet__patient__medecin__utilisateur': utilisateur
        },
        Mesure: {
            'capteur__objet__patient__medecin__utilisateur': utilisateur
        },
        Commande: {
            'actionneur__objet__patient__medecin__utilisateur': utilisateur
        },
    }

    filtre = filtres.get(model)

    if filtre is None:
        return model.objects.none()

    return model.objects.filter(**filtre)


def securiser_formulaire(form, utilisateur):
    if isinstance(form, ObjetForm):
        form.fields['patient'].queryset = donnees_accessibles(
            Patient, utilisateur
        )

    elif isinstance(form, (CapteurForm, ActionneurForm)):
        form.fields['objet'].queryset = donnees_accessibles(
            Objet, utilisateur
        )

    elif isinstance(form, MesureForm):
        form.fields['capteur'].queryset = donnees_accessibles(
            Capteur, utilisateur
        )

    return form


def configuration(type_element):
    if type_element not in CATALOGUE:
        raise Http404('Type inconnu')
    return CATALOGUE[type_element]


@login_required
def tableau(request):

    capteurs = donnees_accessibles(Capteur, request.user).select_related('objet__patient')
    lignes = []
    maintenant = timezone.now()

    for capteur in capteurs:
        derniere = donnees_accessibles(Mesure, request.user).filter(capteur=capteur).first()
        if not capteur.objet.actif:
            etat = 'disabled'

        elif derniere is None:
            etat = 'pending'

        else:
            age_secondes = (maintenant - derniere.date).total_seconds()
            if not 0 <= age_secondes <= MESURE_MAX_AGE_SECONDS:
                etat = 'expired'

            elif(capteur.seuil_critique is not None and derniere.valeur >= capteur.seuil_critique):
                etat = 'critical'

            elif derniere.valeur > capteur.seuil_alerte:
                etat = 'warning'

            else:
                etat = 'normal'

        lignes.append({'capteur': capteur, 'mesure': derniere, 'etat': etat})

    patients = donnees_accessibles(Patient, request.user).order_by('nom')

    return render(request, 'HealthcareProject/tableau.html',
        {
            'nb_patients': donnees_accessibles(Patient, request.user).count(),
            'nb_objets': donnees_accessibles(Objet, request.user).count(),
            'nb_capteurs': capteurs.count(),
            'nb_actionneurs': donnees_accessibles(Actionneur, request.user).count(),
            'patients': patients,
            'lignes': lignes
        }
    )

@login_required
def liste(request, type_element):
    model, form, titre = configuration(type_element)
    q = request.GET.get('q', '').strip()
    elements = donnees_accessibles(model, request.user)
    total_elements = elements.count()

    if type_element == 'patients':
        elements = elements.select_related('medecin')

    elif type_element == 'objets':
        elements = elements.select_related('patient')

    elif type_element in ('capteurs', 'actionneurs'):
        elements = elements.select_related('objet', 'objet__patient')

    elements = elements.filter(nom__icontains=q).order_by('nom', 'pk')
    page = Paginator(elements, 10).get_page(request.GET.get('page'))

    return render(request, 'HealthcareProject/liste.html', {
        'page': page,
        'titre': titre,
        'type_element': type_element,
        'q': q,
        'total_elements': total_elements
    })

@login_required
def fiche(request, type_element, pk):
    model, form, titre = configuration(type_element)

    element = get_object_or_404(
        donnees_accessibles(model, request.user),
        pk=pk
    )

    return render(request, 'HealthcareProject/fiche.html', {
        'element': element,
        'type_element': type_element,
    })



@login_required
def editer(request, type_element, pk=None):
    model, form_class, titre = configuration(type_element)

    element = None
    if pk is not None:
        element = get_object_or_404(
            donnees_accessibles(model, request.user),
            pk=pk
        )

    kwargs = {'instance': element}

    if form_class is PatientForm:
        kwargs['user'] = request.user

    form = form_class(
        request.POST if request.method == 'POST' else None,
        **kwargs
    )

    securiser_formulaire(form, request.user)

    if request.method == 'POST' and form.is_valid():

        if form_class is PatientForm:
            patient = form.save(commit=False)

            if request.user.is_superuser:
                if not patient.medecin_id:
                    form.add_error(
                        'medecin',
                        'Veuillez sélectionner un médecin.'
                    )
                else:
                    patient.save()
            else:
                medecin = getattr(request.user, 'medecin', None)

                if medecin is None:
                    raise PermissionDenied(
                        "Aucun profil médecin associé à ce compte."
                    )

                patient.medecin = medecin
                patient.save()

            if form.errors:
                pass
            else:
                messages.success(request, 'Patient enregistré avec succès.')
                return redirect(
                    'fiche',
                    type_element=type_element,
                    pk=patient.pk
                )

        else:
            element = form.save()
            messages.success(request, 'Enregistrement réussi.')
            return redirect(
                'fiche',
                type_element=type_element,
                pk=element.pk
            )

    return render(request, 'HealthcareProject/formulaire.html', {
        'form': form,
        'titre': ('Modifier : ' if element else 'Ajouter : ') + titre,
        'retour': '/HealthCare/' + type_element + '/',
    })



@login_required
def supprimer(request, type_element, pk):
    model, form, titre = configuration(type_element)

    element = get_object_or_404(
        donnees_accessibles(model, request.user),
        pk=pk
    )

    if request.method == 'POST':
        try:
            element.delete()
        except ProtectedError:
            messages.error(
                request,
                'Suppression refusée : des éléments ou un historique dépendent de cette fiche.'
            )
        else:
            messages.success(request, 'Fiche supprimée.')
            return redirect('liste', type_element=type_element)

    return render(request, 'HealthcareProject/supprimer.html', {
        'element': element,
        'type_element': type_element,
    })



@login_required
def mesures(request):
    form = MesureForm(
        request.POST if request.method == 'POST' else None
    )

    securiser_formulaire(form, request.user)

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Mesure ajoutée.')
        return redirect('mesures')

    mesures_qs = donnees_accessibles(
        Mesure, request.user
    ).select_related('capteur', 'capteur__objet')

    capteur_id = request.GET.get('capteur', '')

    if capteur_id:
        capteur = get_object_or_404(
            donnees_accessibles(Capteur, request.user),
            pk=capteur_id
        )
        mesures_qs = mesures_qs.filter(capteur=capteur)

    return render(request, 'HealthcareProject/mesures.html', {
        'form': form,
        'page': Paginator(
            mesures_qs, 20
        ).get_page(request.GET.get('page')),
        'capteurs': donnees_accessibles(Capteur, request.user),
        'filtre': capteur_id,
    })



@login_required
@require_POST
def commande(request, pk):
    actionneur = get_object_or_404(
        donnees_accessibles(Actionneur, request.user),
        pk=pk
    )

    valeur = request.POST.get('etat')

    if valeur not in ('on', 'off'):
        messages.error(request, 'Choisir Marche ou Arrêt.')
    else:
        try:
            commander(
                actionneur.pk,
                request.user,
                valeur == 'on'
            )
        except ValidationError as erreur:
            messages.error(request, ' '.join(erreur.messages))
        else:
            messages.success(
                request,
                'État simulé enregistré. Aucun matériel réel commandé.'
            )

    return redirect(
        'fiche',
        type_element='actionneurs',
        pk=actionneur.pk
    )



@login_required
def journal(request):
    commandes = donnees_accessibles(
        Commande, request.user
    ).select_related('actionneur', 'utilisateur')

    return render(request, 'HealthcareProject/journal.html', {
        'page': Paginator(
            commandes, 20
        ).get_page(request.GET.get('page')),
    })


@user_passes_test(admin_required, login_url='/comptes/login/')
def gestion_medecins(request):
    medecins = Medecin.objects.select_related('utilisateur').annotate(nombre_patients=Count('patient')).order_by('nom', 'pk')
    total_medecins = medecins.count()
    total_patients = Patient.objects.filter(medecin__isnull=False).count()

    return render(request, 'HealthcareProject/gestion_medecins.html', {
        'medecins': medecins,
        'total_medecins': total_medecins,
        'total_patients': total_patients
    })


@user_passes_test(admin_required, login_url='/comptes/login/')
def creer_medecin(request):

    if request.method == 'POST':
        form = MedecinCreationForm(request.POST)

        if form.is_valid():

            with transaction.atomic():

                user = User.objects.create_user(username=form.cleaned_data['username'], password=form.cleaned_data['password'])

                Medecin.objects.create(utilisateur=user, nom=form.cleaned_data['nom'])

            messages.success(request, 'Le compte du médecin a été créé avec succès.')

            return redirect('gestion_medecins')

    else:
        form = MedecinCreationForm()

    return render(request, 'HealthcareProject/creer_medecin.html', {'form': form})

@login_required
def surveillance(request):

    # Retrieve the connected doctor's profile
    medecin = getattr(request.user, 'medecin', None)

    if medecin is None:
        raise PermissionDenied("Aucun profil médecin associé à ce compte.")

    # Retrieve only the doctor's patients
    patients = Patient.objects.filter(medecin=medecin).order_by('nom')

    # Handle patient selection
    if request.method == 'POST':

        patient_id = request.POST.get('patient_id')

        try:
            patient = patients.get(pk=patient_id)

        except (Patient.DoesNotExist, ValueError, TypeError):
            messages.error(request, 'Patient introuvable ou non autorisé.')

        else:
            medecin.patient_surveille = patient
            medecin.save(update_fields=['patient_surveille'])
            messages.success(request, f'Surveillance de {patient.nom} activée.')

        return redirect('surveillance')

    monitoring_data = get_monitoring_data(medecin)

    return render(request, 'HealthcareProject/surveillance.html',
        {
            'medecin': medecin,
            'patients': patients,
            'patient_selectionne': medecin.patient_surveille,
            'monitoring_patient': monitoring_data['monitoring_patient'],
            'critical_alert': monitoring_data['critical_alert']
        }
    )