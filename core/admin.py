from django.contrib import admin
from .models import Estudiantes, Cursos, Inscripciones, Instructores

# Esto hace que el admin se vea como una tabla organizada
@admin.register(Estudiantes)
class EstudianteAdmin(admin.ModelAdmin):
    list_display = ('EstudianteID', 'Nombre_Completo', 'Email')
    search_fields = ('Nombre_Completo',)

@admin.register(Cursos)
class CursoAdmin(admin.ModelAdmin):
    list_display = ('CursoID', 'Nombre_Curso', 'Costo', 'Estado')

@admin.register(Inscripciones)
class InscripcionAdmin(admin.ModelAdmin):
    list_display = ('InscripcionID', 'EstudianteID', 'CursoID', 'Estado')
    list_filter = ('Estado',) # Filtro lateral para ver Pendientes vs Activas

admin.site.site_header = "Panel de Control LionSchool" 
admin.site.site_title = "Admin PlataformaEdu"      
admin.site.index_title = "Gestión del Sistema Educativo"