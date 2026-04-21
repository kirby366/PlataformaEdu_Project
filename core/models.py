from django.db import models

class Estudiantes(models.Model):
    EstudianteID = models.AutoField(primary_key=True)
    Nombre_Completo = models.CharField(max_length=255)
    Email = models.EmailField(unique=True)
    # Agrega más campos si los tienes en tu tabla de SQL Server
    
    class Meta:
        managed = False  # Esto le dice a Django que la tabla ya existe en SQL Server
        db_table = 'Estudiantes'

class Cursos(models.Model):
    CursoID = models.AutoField(primary_key=True)
    Nombre_Curso = models.CharField(max_length=255)
    Costo = models.DecimalField(max_digits=10, decimal_places=2)
    Estado = models.CharField(max_length=50)
    
    class Meta:
        managed = False
        db_table = 'Cursos'

class Instructores(models.Model):
    InstructorID = models.AutoField(primary_key=True)
    Nombre_Completo = models.CharField(max_length=255)
    Especialidad = models.CharField(max_length=100)
    
    class Meta:
        managed = False
        db_table = 'Instructores'

class Inscripciones(models.Model):
    InscripcionID = models.AutoField(primary_key=True)
    EstudianteID = models.ForeignKey(Estudiantes, on_delete=models.DO_NOTHING, db_column='EstudianteID')
    CursoID = models.ForeignKey(Cursos, on_delete=models.DO_NOTHING, db_column='CursoID')
    Estado = models.CharField(max_length=50)
    
    class Meta:
        managed = False
        db_table = 'Inscripciones'