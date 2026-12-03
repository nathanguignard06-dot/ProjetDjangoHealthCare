"""
URL configuration for HealthcareConfig project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from HealthcareProject import views
from HealthcareProject.api import MonitoringView, PatientHistoryView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('comptes/', include('django.contrib.auth.urls')),
    path('api/', include('HealthcareProject.api_urls')),
    path('api/monitoring/', MonitoringView.as_view(), name='monitoring'),
    path('api/patient-history/<int:patient_id>/', PatientHistoryView.as_view(), name='patient_history'),
    path('', views.tableau, name='tableau'),
    path('surveillance/', views.surveillance, name='surveillance'),
    path('mesures/', views.mesures, name='mesures'),
    path('journal/', views.journal, name='journal'),
    path('commande/<int:pk>/', views.commande, name='commande'),
    path('HealthCare/<str:type_element>/', views.liste, name='liste'),
    path('HealthCare/<str:type_element>/ajouter/', views.editer, name='ajouter'),
    path('HealthCare/<str:type_element>/<int:pk>/', views.fiche, name='fiche'),
    path('HealthCare/<str:type_element>/<int:pk>/modifier/', views.editer, name='modifier'),
    path('HealthCare/<str:type_element>/<int:pk>/supprimer/', views.supprimer, name='supprimer'),
    path('gestion-medecins/', views.gestion_medecins, name='gestion_medecins'),
    path('gestion-medecins/creer/', views.creer_medecin, name='creer_medecin'),
]
