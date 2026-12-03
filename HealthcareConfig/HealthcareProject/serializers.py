
from django.core.exceptions import ValidationError as ErreurDjango
from rest_framework import serializers

from .models import (
    Objet, Capteur, Actionneur, Mesure, Commande, Patient
)


class AccesMedecinSerializer(serializers.ModelSerializer):
    """
    Restreint les choix des clés étrangères aux données
    appartenant au médecin connecté.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        request = self.context.get('request')

        if request is None:
            return

        utilisateur = request.user

        if utilisateur.is_superuser:
            return

        filtres = {
            (Objet, 'patient'): (
                Patient, {'medecin__utilisateur': utilisateur}
            ),
            (Capteur, 'objet'): (
                Objet, {'patient__medecin__utilisateur': utilisateur}
            ),
            (Actionneur, 'objet'): (
                Objet, {'patient__medecin__utilisateur': utilisateur}
            ),
            (Mesure, 'capteur'): (
                Capteur, {'objet__patient__medecin__utilisateur': utilisateur}
            ),
            (Commande, 'actionneur'): (
                Actionneur, {'objet__patient__medecin__utilisateur': utilisateur}
            ),
        }

        for nom_champ, champ in self.fields.items():
            configuration = filtres.get((self.Meta.model, nom_champ))

            if configuration:
                modele, filtre = configuration
                champ.queryset = modele.objects.filter(**filtre)


class SerializerValide(AccesMedecinSerializer):

    def validate(self, attrs):
        model = self.Meta.model
        instance = self.instance or model()

        for cle, valeur in attrs.items():
            setattr(instance, cle, valeur)

        try:
            instance.full_clean()
        except ErreurDjango as erreur:
            detail = (
                erreur.message_dict
                if hasattr(erreur, 'message_dict')
                else erreur.messages
            )
            raise serializers.ValidationError(detail)

        return attrs


class ObjetSerializer(SerializerValide):
    class Meta:
        model = Objet
        fields = [
            'id', 'patient', 'nom', 'emplacement',
            'description', 'actif'
        ]


class CapteurSerializer(SerializerValide):
    unite = serializers.ReadOnlyField()

    class Meta:
        model = Capteur
        fields = [
            'id', 'objet', 'nom', 'type_mesure',
            'seuil_alerte', 'seuil_critique', 'unite'
        ]


class ActionneurSerializer(SerializerValide):
    class Meta:
        model = Actionneur
        fields = ['id', 'objet', 'nom', 'type_action', 'etat']
        read_only_fields = ['etat']


class MesureSerializer(SerializerValide):
    class Meta:
        model = Mesure
        fields = ['id', 'capteur', 'valeur', 'date']
        read_only_fields = ['date']


class CommandeSerializer(AccesMedecinSerializer):
    class Meta:
        model = Commande
        fields = [
            'id', 'actionneur', 'utilisateur',
            'etat_demande', 'date'
        ]
        read_only_fields = ['id', 'utilisateur', 'date']


class PatientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = [
            'id', 'nom', 'agePatient',
            'numTelephone', 'descriptionPatient'
        ]
        read_only_fields = fields
