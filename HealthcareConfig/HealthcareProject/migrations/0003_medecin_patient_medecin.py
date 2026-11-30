
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def create_default_doctor(apps, schema_editor):
    Medecin = apps.get_model('HealthcareProject', 'Medecin')
    db_alias = schema_editor.connection.alias

    doctor = Medecin.objects.using(db_alias).create(
        nom='Dr. Test'
    )

    Patient = apps.get_model('HealthcareProject', 'Patient')

    Patient.objects.using(db_alias).all().update(
        medecin_id=doctor.pk
    )


class Migration(migrations.Migration):

    dependencies = [
        ('HealthcareProject', '0002_alter_patient_options_rename_nompatient_patient_nom'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Medecin',
            fields=[
                ('id', models.BigAutoField(
                    auto_created=True,
                    primary_key=True,
                    serialize=False,
                    verbose_name='ID'
                )),
                ('nom', models.CharField(max_length=100)),
                ('utilisateur', models.OneToOneField(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='medecin',
                    to=settings.AUTH_USER_MODEL
                )),
            ],
            options={
                'ordering': ['nom'],
            },
        ),
        migrations.AddField(
            model_name='patient',
            name='medecin',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='patient',
                to='HealthcareProject.medecin'
            ),
        ),
        migrations.RunPython(
            create_default_doctor,
            migrations.RunPython.noop
        ),
        migrations.AlterField(
            model_name='patient',
            name='medecin',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='patient',
                to='HealthcareProject.medecin'
            ),
        ),
    ]
