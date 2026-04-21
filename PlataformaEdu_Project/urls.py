from django.contrib import admin
from django.urls import path, include
from core import views  
from django.views.generic.base import RedirectView
from django.conf import settings

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    
    
    path('', views.redireccionar_por_rol, name='home'),
    path('instructor-panel/', views.panel_instructor, name='panel_instructor'),
    path('panel_estudiante/', views.panel_estudiante, name='panel_estudiante'),
    
    
    path('buscar-cursos/', views.buscar_cursos, name='buscar_cursos'),
    path('pagar/<int:inscripcion_id>/', views.pagar_colegiatura, name='pagar_colegiatura'),
    path('ticket/<int:inscripcion_id>/', views.generar_ticket, name='generar_ticket'),
    path('mis-pagos/', views.lista_pagos_pendientes, name='lista_pagos'),
    path('inscribir/<int:curso_id>/', views.inscribir_materia, name='inscribir_materia'),
    path('guardar_calificacion/<int:inscripcion_id>/', views.guardar_calificacion, name='guardar_calificacion'),
    path('favicon.ico', RedirectView.as_view(url=settings.STATIC_URL + 'core/img/leon.ico')),
    path('perfil/', views.perfil, name='perfil'),
    path('registro/', views.registro_nuevo_ingreso, name='registro_alumno'),
    path('redireccionar/', views.redireccionar_por_rol, name='redireccionar_por_rol'),
]