
from django.core.exceptions import ValidationError as ErreurDjango
from django.db.models.deletion import ProtectedError

from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import (
    Objet, Capteur, Actionneur, Mesure, Commande, Patient
)

from .serializers import (
    ObjetSerializer, CapteurSerializer, ActionneurSerializer,
    MesureSerializer, CommandeSerializer, PatientSerializer
)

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


class CommandeViewSet(
    AccesMedecinMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet
):
    queryset = Commande.objects.select_related(
        'actionneur', 'utilisateur'
    ).all()

    serializer_class = CommandeSerializer

    def perform_create(self, serializer):
        serializer.save(utilisateur=self.request.user)


class PatientViewSet(AccesMedecinMixin, ReadOnlyModelViewSet):
    queryset = Patient.objects.all()
    serializer_class = PatientSerializer
