from datetime import timedelta
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError as ErreurDjango
from django.db.models.deletion import ProtectedError

from rest_framework import mixins, viewsets
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import Objet, Capteur, Actionneur, Mesure, Commande, Patient, Medecin


from .serializers import ObjetSerializer, CapteurSerializer, ActionneurSerializer, MesureSerializer, CommandeSerializer, PatientSerializer


from .services import commander, get_monitoring_data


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

    def get_medecin(self):
        try:
            return Medecin.objects.get(utilisateur=self.request.user)

        except Medecin.DoesNotExist:
            return None

    def get(self, request):

        medecin = self.get_medecin()

        if medecin is None:
            return Response({'error': 'Aucun médecin associé à cet utilisateur.'}, status=403)

        return Response(get_monitoring_data(medecin))

    def post(self, request):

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

    # ==========================================
# HISTORICAL PATIENT MEASUREMENTS
# ==========================================

class PatientHistoryView(APIView):
    permission_classes = [IsAuthenticated]
    TIME_RANGES = {
        '1h': timedelta(hours=1),
        '24h': timedelta(hours=24),
        '7d': timedelta(days=7)
    }

    def get(self, request, patient_id):
        patients = Patient.objects.all()
        if not request.user.is_superuser:
            patients = patients.filter(medecin__utilisateur=request.user)

        patient = get_object_or_404(patients, pk=patient_id)
        periode = request.query_params.get('period', '24h')
        if periode not in self.TIME_RANGES:
            return Response({'error': 'Période invalide. Utiliser 1h, 24h ou 7d.'}, status=400)

        maintenant = timezone.now()
        date_debut = (maintenant - self.TIME_RANGES[periode])
        capteurs = Capteur.objects.filter(objet__patient=patient)
        historique = {'heart': [], 'body_temp': []}
        for capteur in capteurs:
            mesures = Mesure.objects.filter(capteur=capteur, date__gte=date_debut, date__lte=maintenant).order_by('date', 'id')
            donnees_capteur = {
                'capteur_id': capteur.id,
                'nom': capteur.nom,
                'unite': capteur.unite,
                'actif': capteur.objet.actif,
                'seuil_alerte': float(capteur.seuil_alerte),
                'seuil_critique': (float(capteur.seuil_critique)
                    if capteur.seuil_critique is not None
                    else None
                ),
                'mesures': [
                    {
                        'date': mesure.date,
                        'valeur': float(mesure.valeur)
                    }
                    for mesure in mesures
                ]
            }

            if capteur.type_mesure in historique:
                historique[capteur.type_mesure].append(donnees_capteur)

        return Response({'patient': {'id': patient.id, 'nom': patient.nom},
            'period': periode,
            'date_debut': date_debut,
            'date_fin': maintenant,
            'historique': historique
        })