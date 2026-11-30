
from django.core.exceptions import ValidationError as ErreurDjango
from django.db.models.deletion import ProtectedError
from datetime import timedelta
from django.utils import timezone

from rest_framework import mixins, viewsets
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import Objet, Capteur, Actionneur, Mesure, Commande, Patient, Medecin


from .serializers import ObjetSerializer, CapteurSerializer, ActionneurSerializer, MesureSerializer, CommandeSerializer, PatientSerializer


from .services import commander


class AccesMedecinMixin:
    """
    Filtre les données selon le médecin associé à l'utilisateur.
    Le superutilisateur peut accéder à toutes les données.
    """

    def get_queryset(self):
        model = self.queryset.model

        if self.request.user.is_superuser:
            return self.queryset.all()

        filtres = {
            Patient: {
                'medecin__utilisateur': self.request.user
            },
            Objet: {
                'patient__medecin__utilisateur': self.request.user
            },
            Capteur: {
                'objet__patient__medecin__utilisateur': self.request.user
            },
            Actionneur: {
                'objet__patient__medecin__utilisateur': self.request.user
            },
            Mesure: {
                'capteur__objet__patient__medecin__utilisateur': self.request.user
            },
            Commande: {
                'actionneur__objet__patient__medecin__utilisateur': self.request.user
            },
        }

        filtre = filtres.get(model)

        if filtre is None:
            return model.objects.none()

        return self.queryset.filter(**filtre)


class HealthcareViewSet(AccesMedecinMixin, viewsets.ModelViewSet):

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError(
                'Suppression refusée : des éléments ou un historique dépendent de cette fiche.'
            )


class ObjetViewSet(HealthcareViewSet):
    queryset = Objet.objects.select_related('patient').all()
    serializer_class = ObjetSerializer


class CapteurViewSet(HealthcareViewSet):
    queryset = Capteur.objects.select_related('objet').all()
    serializer_class = CapteurSerializer


class ActionneurViewSet(HealthcareViewSet):
    queryset = Actionneur.objects.select_related('objet').all()
    serializer_class = ActionneurSerializer

    @action(detail=True, methods=['post'])
    def commander(self, request, pk=None):
        element = self.get_object()

        valeur = request.data.get('etat')

        if valeur not in ('on', 'off'):
            raise ValidationError({
                'etat': 'Utiliser on ou off.'
            })

        try:
            element = commander(
                element.pk,
                request.user,
                valeur == 'on'
            )
        except ErreurDjango as erreur:
            raise ValidationError(erreur.messages)

        return Response(self.get_serializer(element).data)


class MesureViewSet(
    AccesMedecinMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet
):
    queryset = Mesure.objects.select_related(
        'capteur', 'capteur__objet'
    ).all()

    serializer_class = MesureSerializer


class CommandeViewSet(AccesMedecinMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Commande.objects.select_related('actionneur', 'utilisateur').all()

    serializer_class = CommandeSerializer

    def perform_create(self, serializer):
        serializer.save(utilisateur=self.request.user)


class PatientViewSet(AccesMedecinMixin, ReadOnlyModelViewSet):
    queryset = Patient.objects.all()
    serializer_class = PatientSerializer


class MonitoringView(APIView):
    permission_classes = [IsAuthenticated]

    # Ignore measurements older than 2 minutes
    MESURE_MAX_AGE_SECONDS = 120

    def get_medecin(self):
        try:
            return Medecin.objects.get(utilisateur=self.request.user)
        except Medecin.DoesNotExist:
            return None

    def get_patient_data(self, patient):
        """
        Retrieves the latest measurement of each sensor
        belonging to a patient.
        """

        if patient is None:
            return None

        mesures = []

        objets = patient.objets.filter(actif=True).prefetch_related('capteurs__mesures')

        maintenant = timezone.now()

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
                        if capteur.seuil_critique is not None else None
                    ),
                    'recent': (
                        0 <= age_secondes <= self.MESURE_MAX_AGE_SECONDS
                    )
                })

        return {
            'id': patient.id,
            'nom': patient.nom,
            'age': patient.agePatient,
            'mesures': mesures
        }

    def get(self, request):
        medecin = self.get_medecin()

        if medecin is None:
            return Response({'error': 'Aucun médecin associé à cet utilisateur.'}, status=403)

        # Retrieve the doctor's selected patient
        patient_selectionne = medecin.patient_surveille

        # Retrieve all patients belonging to this doctor
        patients = Patient.objects.filter(medecin=medecin).prefetch_related('objets__capteurs__mesures')

        patients_critiques = []

        for patient in patients:

            patient_data = self.get_patient_data(patient)

            if patient_data is None:
                continue

            for mesure in patient_data['mesures']:

                # Only recent measurements can trigger an override
                if not mesure['recent']:
                    continue

                seuil = mesure['seuil_critique']

                if seuil is None:
                    continue

                # Current configuration uses upper thresholds
                if mesure['valeur'] >= seuil:

                    patients_critiques.append({
                        'patient': patient_data,
                        'alerte': {
                            'type': mesure['type'],
                            'valeur': mesure['valeur'],
                            'unite': mesure['unite'],
                            'date': mesure['date']
                        }
                    })

        # Select the most recently recorded critical measurement
        patients_critiques.sort(
            key=lambda item: (
                item['alerte']['date'],
                item['patient']['id']
            ),
            reverse=True
        )

        alerte_critique = (
            patients_critiques[0]
            if patients_critiques
            else None
        )

        # Critical patient takes priority over selected patient
        if alerte_critique is not None:
            patient_prioritaire = alerte_critique['patient']
        else:
            patient_prioritaire = self.get_patient_data(
                patient_selectionne
            )

        return Response({
            'selected_patient': (self.get_patient_data(patient_selectionne)),
            'critical_alert': alerte_critique,
            'monitoring_patient': patient_prioritaire
        })

    def post(self, request):
        """
        Allows the doctor to select a patient for monitoring.
        """

        medecin = self.get_medecin()

        if medecin is None:
            return Response({'error': 'Aucun médecin associé à cet utilisateur.'}, status=403)

        patient_id = request.data.get('patient_id')

        if patient_id is None:
            return Response({'error': 'patient_id est obligatoire.'}, status=400)

        try:
            patient = Patient.objects.get(id=patient_id, medecin=medecin)
        except (Patient.DoesNotExist, ValueError, TypeError):
            return Response({'error': 'Patient introuvable ou non autorisé.'}, status=404)

        medecin.patient_surveille = patient
        medecin.save(update_fields=['patient_surveille'])

        return Response({
            'message': 'Patient sélectionné pour surveillance.',
            'patient_id': patient.id,
            'patient_nom': patient.nom
        })
