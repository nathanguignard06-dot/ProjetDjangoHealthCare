from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Actionneur, Commande, Patient


# ==========================================
# ACTUATOR COMMANDS
# ==========================================

@transaction.atomic
def commander(actionneur_id, utilisateur, etat):
    actionneur = Actionneur.objects.select_for_update().get(pk=actionneur_id)

    if not actionneur.objet.actif:
        raise ValidationError('Objet désactivé : commande refusée.')

    actionneur.etat = etat
    actionneur.save(update_fields=['etat'])

    Commande.objects.create(actionneur=actionneur, utilisateur=utilisateur, etat_demande=etat,)
    return actionneur


# ==========================================
# PATIENT MONITORING
# ==========================================

MESURE_MAX_AGE_SECONDS = 120

def get_patient_data(patient):
    """
    Retrieves the latest measurement of each sensor
    belonging to a patient.
    """

    if patient is None:
        return None

    mesures = []
    maintenant = timezone.now()

    objets = patient.objets.filter(actif=True).prefetch_related('capteurs')

    for objet in objets:
        for capteur in objet.capteurs.all():

            mesure = capteur.mesures.order_by('-date', '-id').first()

            if mesure is None:
                continue

            age_secondes = (maintenant - mesure.date).total_seconds()

            mesures.append({
                'capteur_id': capteur.id,
                'type': capteur.type_mesure,
                'valeur': float(mesure.valeur),
                'unite': capteur.unite,
                'date': mesure.date,
                'seuil_alerte': float(capteur.seuil_alerte),
                'seuil_critique': (
                    float(capteur.seuil_critique)
                    if capteur.seuil_critique is not None
                    else None
                ),
                'recent': (
                    0 <= age_secondes <= MESURE_MAX_AGE_SECONDS
                )
            })

    return {
        'id': patient.id,
        'nom': patient.nom,
        'age': patient.agePatient,
        'mesures': mesures
    }


def get_monitoring_data(medecin):
    """
    Determines which patient should currently
    be monitored by the doctor's ESP32.
    """

    patients = Patient.objects.filter(medecin=medecin)
    patients_critiques = []
    patients_critiques_expires = []
    donnees_patients = {}

    # Evaluate all patients belonging to the doctor
    for patient in patients:
        patient_data = get_patient_data(patient)
        donnees_patients[patient.id] = patient_data
        for mesure in patient_data['mesures']:
            seuil = mesure['seuil_critique']

            if seuil is None:
                continue

            # Detect critical measurements
            if mesure['valeur'] >= seuil:
                alerte = {
                    'patient': patient_data,
                    'alerte': {
                        'capteur_id': mesure['capteur_id'],
                        'type': mesure['type'],
                        'valeur': mesure['valeur'],
                        'unite': mesure['unite'],
                        'date': mesure['date'],
                        'recent': mesure['recent']
                    }
                }

                if mesure['recent']:
                    patients_critiques.append(alerte)
                else:
                    patients_critiques_expires.append(alerte)

    # Prioritize the most recent critical measurements
    patients_critiques.sort(key=lambda item: (item['alerte']['date'], item['patient']['id']), reverse=True)
    patients_critiques_expires.sort(key=lambda item: (item['alerte']['date'], item['patient']['id']), reverse=True)
    alerte_critique = (
        patients_critiques[0]
        if patients_critiques
        else None
    )

    alerte_critique_expiree = (
        patients_critiques_expires[0]
        if patients_critiques_expires
        else None
    )

    patient_selectionne = donnees_patients.get(medecin.patient_surveille_id)

    # Determine monitoring priority and state
    if alerte_critique is not None:
        patient_prioritaire = alerte_critique['patient']
        monitoring_state = 'CRITICAL'
    elif alerte_critique_expiree is not None:
        patient_prioritaire = alerte_critique_expiree['patient']
        monitoring_state = 'STALE_CRITICAL'
    else:
        patient_prioritaire = patient_selectionne
        if patient_prioritaire is None:
            monitoring_state = 'NO_PATIENT'
        else:
            mesures_recentes = [
                mesure for mesure in patient_prioritaire['mesures']
                if mesure['recent']
            ]

            capteurs_recents = {mesure['capteur_id'] for mesure in mesures_recentes}
            capteurs_requis = {
                capteur.id
                for objet in patients.get(pk=patient_prioritaire['id']).objets.filter(actif=True).prefetch_related('capteurs')
                for capteur in objet.capteurs.all()
            }

            if any(mesure['valeur'] >= mesure['seuil_alerte'] for mesure in mesures_recentes):
                monitoring_state = 'WARNING'
            elif not capteurs_requis or not capteurs_requis.issubset(capteurs_recents):
                monitoring_state = 'DATA_UNAVAILABLE'
            else:
                monitoring_state = 'NORMAL'

    return {
        'selected_patient': patient_selectionne,
        'critical_alert': alerte_critique,
        'stale_critical_alert': alerte_critique_expiree,
        'monitoring_patient': patient_prioritaire,
        'monitoring_state': monitoring_state
    }