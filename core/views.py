from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.db import connection, DatabaseError, IntegrityError, transaction
from django.contrib import messages
from django.shortcuts import render, get_object_or_404
from .models import Estudiantes, Cursos, Inscripciones, Instructores
from reportlab.pdfgen import canvas
from django.http import HttpResponse
import uuid 


@login_required
def redireccionar_por_rol(request):
    if request.user.is_superuser:
        return redirect('/admin/')
    elif request.user.groups.filter(name='Instructor').exists():
        return redirect('panel_instructor')
    elif request.user.groups.filter(name='Estudiante').exists():
        return redirect('panel_estudiante')
    return redirect('/panel_estudiante/')


@login_required
def panel_instructor(request):
    usuario_actual = request.user.username # Asume que username Django = usuario SQL Server

    with connection.cursor() as cursor:
        # 1. Obtener datos SQL Server del instructor logueado
        cursor.execute("""
            SELECT InstructorID, Nombre_Completo, Especialidad, Cedula_Profesional
            FROM dbo.Instructores
            WHERE Usuario = %s
        """, [usuario_actual])
        instructor_info = cursor.fetchone()
        
        # 2. Tu consulta SQL original para agrupar por curso
        cursor.execute("""
            SELECT 
                E.EstudianteID, 
                E.Nombre_Completo, 
                C.Nombre_Curso,
                I.InscripcionID
            FROM dbo.Inscripciones I
            JOIN dbo.Estudiantes E ON I.EstudianteID = E.EstudianteID
            JOIN dbo.Cursos C ON I.CursoID = C.CursoID
            JOIN dbo.Instructores Ins ON C.InstructorID = Ins.InstructorID
            WHERE I.Estado = 'Activa' 
            AND Ins.Usuario = %s
        """, [usuario_actual])
        alumnos = cursor.fetchall()
    
    contexto = {
        'datos_sql': alumnos,
        'instructor': {
            'id': instructor_info[0],
            'Nombre_Completo': instructor_info[1],
            'Especialidad': instructor_info[2],
            'Cedula_Profesional': instructor_info[3],
        } if instructor_info else None
    }
    return render(request, 'instructor_panel.html', contexto)

@login_required
def panel_estudiante(request):
    # El username aquí es el correo que pusiste en el login
    correo_usuario = request.user.username 
    
    with connection.cursor() as cursor:
        cursor.execute("OPEN SYMMETRIC KEY ClaveSimetricaEducacion DECRYPTION BY CERTIFICATE CertificadoEducacion;")
        
        query = """
            SELECT 
                C.Nombre_Curso, 
                I.Fecha_Inscripcion, 
                I.Estado, 
                ISNULL(CAST(I.Calificacion AS VARCHAR), 'Pte'),
                ISNULL(CAST(DecryptByKey(I.Comentarios) AS VARCHAR(MAX)), 'Sin comentarios'),
                I.InscripcionID
            FROM dbo.Inscripciones I
            JOIN dbo.Cursos C ON I.CursoID = C.CursoID
            JOIN dbo.Estudiantes Est ON I.EstudianteID = Est.EstudianteID
            WHERE Est.Email = %s  -- <--- CAMBIAMOS ESTA LÍNEA PARA BUSCAR POR CORREO
        """
        
        cursor.execute(query, [correo_usuario])
        mis_cursos = cursor.fetchall()
        
        cursor.execute("CLOSE SYMMETRIC KEY ClaveSimetricaEducacion;")
    
    return render(request, 'estudiante_panel.html', {'mis_cursos': mis_cursos})

@login_required
def modulo_pagos(request):
    nombre_limpio = request.user.username.replace('_', ' ')
    
    with connection.cursor() as cursor:
        
        query_inscripciones = """
            SELECT I.InscripcionID, C.Nombre_Curso, 
                   ISNULL(CAST(MAX(E.Calificacion) AS VARCHAR), 'Pendiente')
            FROM Inscripciones I
            JOIN Cursos C ON I.CursoID = C.CursoID
            JOIN Estudiantes Est ON I.EstudianteID = Est.EstudianteID
            LEFT JOIN Evaluaciones E ON I.InscripcionID = E.InscripcionID
            WHERE Est.Nombre_Completo = %s
            GROUP BY I.InscripcionID, C.Nombre_Curso
        """
        cursor.execute(query_inscripciones, [nombre_limpio])
        mis_cursos = cursor.fetchall()

        
        if request.method == "POST":
            inscripcion_id = request.POST.get('inscripcion_id')
            monto = 1500.00 
            referencia = f"TICKET-{uuid.uuid4().hex[:6].upper()}"
            
            
            cursor.execute("""
                INSERT INTO Pagos (PagoID, InscripcionID, Fecha_Pago, Metodo_Pago, Monto, Referencia_Pago)
                VALUES ((NEXT VALUE FOR pagos_Secuencia), %s, GETDATE(), 'Tarjeta Simulada', %s, CONVERT(VARBINARY(MAX), %s))
            """, [inscripcion_id, monto, referencia])
            return redirect('modulo_pagos')

        
        query_pagos = """
            SELECT P.Fecha_Pago, C.Nombre_Curso, P.Monto, 
                   CAST(P.Referencia_Pago AS VARCHAR(MAX)) as Ref
            FROM Pagos P
            JOIN Inscripciones I ON P.InscripcionID = I.InscripcionID
            JOIN Cursos C ON I.CursoID = C.CursoID
        """
        cursor.execute(query_pagos)
        historial = cursor.fetchall()

    return render(request, 'pagos.html', {
        'cursos': mis_cursos,
        'pagos': historial
    })

@login_required
def buscar_cursos(request):
    with connection.cursor() as cursor:
        
        cursor.execute("SELECT EstudianteID FROM Estudiantes WHERE Email = %s", [request.user.username])
        row = cursor.fetchone()
        
        
        est_id = row[0] if row else 23 

        query = """
            SELECT CursoID, Nombre_Curso, Categoria, Cupo 
            FROM Cursos 
            WHERE Estado = 'Disponible' 
            AND CursoID NOT IN (
                SELECT CursoID FROM Inscripciones WHERE EstudianteID = %s
            )
        """
        cursor.execute(query, [est_id])
        cursos_disponibles = cursor.fetchall()

    return render(request, 'buscar_cursos.html', {'cursos': cursos_disponibles})

@login_required
def generar_ticket(request, inscripcion_id):
    # Usamos el ID de inscripción que viene de la URL
    with connection.cursor() as cursor:
        cursor.execute("SET NOCOUNT ON;")
        cursor.execute("""
            SELECT 
                E.Nombre_Completo, 
                C.Nombre_Curso, 
                ISNULL(P.Monto, 0.00), 
                ISNULL(P.Fecha_Pago, GETDATE()), 
                ISNULL(P.Metodo_Pago, 'Pendiente'), 
                ISNULL(P.PagoID, 0),
                E.EstudianteID
            FROM dbo.Inscripciones I
            INNER JOIN dbo.Cursos C ON I.CursoID = C.CursoID
            INNER JOIN dbo.Estudiantes E ON I.EstudianteID = E.EstudianteID
            LEFT JOIN dbo.Pagos P ON I.InscripcionID = P.InscripcionID
            WHERE I.InscripcionID = %s
        """, [inscripcion_id])
        res = cursor.fetchone()

    if not res:
        messages.error(request, "No se encontraron datos para este comprobante.")
        return redirect('panel_estudiante')

    # IMPORTANTE: El diccionario debe llamarse 'ticket' para que tu HTML lo entienda
    contexto = {
        'ticket': {
            'estudiante': res[0],
            'materia': res[1],
            'monto': res[2],
            'fecha': res[3],
            'metodo': res[4],
            'pago_id': res[5],
            'matricula': res[6],
            'folio': f"FOL-{uuid.uuid4().hex[:8].upper()}", # Usamos uuid para un folio único
            'inscripcion_id': inscripcion_id
        }
    }
    
    return render(request, 'generar_ticket.html', contexto)

@login_required
def lista_pagos_pendientes(request):
    nombre_usuario = request.user.username.replace('_', ' ')
    with connection.cursor() as cursor:
        
        cursor.execute("""
            SELECT 
                I.InscripcionID, 
                C.Nombre_Curso, 
                C.Costo, 
                I.Fecha_Inscripcion
            FROM Inscripciones I
            JOIN Cursos C ON I.CursoID = C.CursoID
            JOIN Estudiantes E ON I.EstudianteID = E.EstudianteID
            WHERE E.Nombre_Completo = %s AND I.Estado = 'Pendiente'
        """, [nombre_usuario])
        pagos = cursor.fetchall()

    return render(request, 'pagos_pendientes.html', {'pagos': pagos})

@login_required
def inscribir_materia(request, curso_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT EstudianteID FROM dbo.Estudiantes WHERE Email = %s", [request.user.email])
            row = cursor.fetchone()
            if not row: return redirect('panel_estudiante')
            est_id = row[0]

            cursor.execute("SELECT InstructorID FROM dbo.Cursos WHERE CursoID = %s", [curso_id])
            instructor_row = cursor.fetchone()
            instructor_id = instructor_row[0] if instructor_row else 1

            cursor.execute("""
                INSERT INTO dbo.Inscripciones (EstudianteID, CursoID, InstructorID, Fecha_Inscripcion, Estado)
                VALUES (%s, %s, %s, GETDATE(), 'Pendiente');
                SELECT SCOPE_IDENTITY();
            """, [est_id, curso_id, instructor_id])
            
            nueva_inscripcion_id = int(cursor.fetchone()[0])

        return redirect('pagar_colegiatura', inscripcion_id=nueva_inscripcion_id)
    except Exception as e:
        return redirect('panel_estudiante')

@login_required
def guardar_calificacion(request, inscripcion_id):
    if request.method == 'POST':
        
        calificacion = request.POST.get('calificacion')
        comentario_raw = request.POST.get('comentario')

        comentario_final = comentario_raw if comentario_raw else "Sin comentarios del docente."

        with connection.cursor() as cursor:
            
            cursor.execute("OPEN SYMMETRIC KEY ClaveSimetricaEducacion DECRYPTION BY CERTIFICATE CertificadoEducacion;")
            
            query = """
                UPDATE dbo.Inscripciones 
                SET Calificacion = %s, 
                    Comentarios = EncryptByKey(Key_GUID('ClaveSimetricaEducacion'), %s)
                WHERE InscripcionID = %s
            """
            cursor.execute(query, [calificacion, comentario_final, inscripcion_id])
            
            cursor.execute("CLOSE SYMMETRIC KEY ClaveSimetricaEducacion;")
            
        return redirect('panel_instructor')

def perfil_estudiante(request):
    # Usamos SQL directo para mantener consistencia con tu panel
    nombre_usuario = request.user.username.replace('_', ' ')
    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM dbo.Estudiantes WHERE Email = %s", [request.user.email])
        estudiante_info = cursor.fetchone()
    
    return render(request, 'perfil.html', {'estudiante': estudiante_info})

# views.py

def registro_nuevo_ingreso(request):
    def obtener_cursos():
        with connection.cursor() as cursor:
            cursor.execute("SELECT CursoID, Nombre_Curso, Costo, Cupo FROM dbo.Cursos")
            return cursor.fetchall()
            
    cursos_disponibles = obtener_cursos()
    carreras = ['Ingeniería en Sistemas Computacionales', 'Ingeniería en Software']
    
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        correo = request.POST.get('correo')
        password = request.POST.get('password')
        telefono = request.POST.get('telefono')
        direccion = request.POST.get('direccion')
        materias = request.POST.getlist('materias') # Lista de IDs

        try:
            with transaction.atomic():
                user = User.objects.create_user(username=correo, email=correo, password=password)
                user.first_name = nombre
                user.save()

                with connection.cursor() as cursor:
                    cursor.execute("SELECT ISNULL(MAX(EstudianteID), 0) + 1 FROM dbo.Estudiantes")
                    nuevo_estudiante_id = cursor.fetchone()[0]
                    
                    cursor.execute("""
                        INSERT INTO dbo.Estudiantes (EstudianteID, Nombre_Completo, Email, Telefono, Direccion, FechaRegistro)
                        VALUES (%s, %s, %s, %s, %s, GETDATE())
                    """, [nuevo_estudiante_id, nombre, correo, telefono, direccion])

                    # Mantenemos tu lógica pero iteramos la lista
                    inscripcion_id_principal = None
                    if materias:
                        for idx, curso_id in enumerate(materias):
                            sql_inscripcion = """
                                SET NOCOUNT ON;
                                DECLARE @TempID TABLE (ID INT);
                                INSERT INTO dbo.Inscripciones (EstudianteID, CursoID, Fecha_Inscripcion, Estado)
                                OUTPUT INSERTED.InscripcionID INTO @TempID
                                VALUES (%s, %s, GETDATE(), 'Pendiente');
                                SELECT ID FROM @TempID;
                            """
                            cursor.execute(sql_inscripcion, [nuevo_estudiante_id, curso_id])
                            res = cursor.fetchone()
                            if idx == 0: # Guardamos el primero para el redirect
                                inscripcion_id_principal = res[0]

            if inscripcion_id_principal:
                # Volvemos a usar inscripcion_id para que tu URL no explote
                return redirect('pagar_colegiatura', inscripcion_id=int(inscripcion_id_principal))
            return redirect('login')

        except Exception as e:
            return render(request, 'registro.html', {'error': f'Error: {e}', 'cursos': cursos_disponibles, 'carreras': carreras})

    return render(request, 'registro.html', {'cursos': cursos_disponibles, 'carreras': carreras})

def pagar_colegiatura(request, inscripcion_id):
    with connection.cursor() as cursor:
        # Obtenemos al estudiante dueño de esa inscripción
        cursor.execute("SELECT EstudianteID FROM dbo.Inscripciones WHERE InscripcionID = %s", [inscripcion_id])
        estudiante_res = cursor.fetchone()
        
        if not estudiante_res:
            return redirect('perfil')
        
        est_id = estudiante_res[0]

        # Calculamos el total de TODAS sus materias pendientes
        cursor.execute("""
            SELECT 
                E.Nombre_Completo, 
                STRING_AGG(C.Nombre_Curso, ', ') AS Materias, 
                SUM(C.Costo) AS Total
            FROM dbo.Inscripciones I
            INNER JOIN dbo.Estudiantes E ON I.EstudianteID = E.EstudianteID
            INNER JOIN dbo.Cursos C ON I.CursoID = C.CursoID
            WHERE I.EstudianteID = %s AND I.Estado = 'Pendiente'
            GROUP BY E.Nombre_Completo
        """, [est_id])
        datos = cursor.fetchone()

    contexto = {
        'nombre_alumno': datos[0] if datos else "Error",
        'nombre_materia': datos[1] if datos else "N/A",
        'total_pagar': datos[2] if datos else 0,
        'inscripcion_id': inscripcion_id
    }

    if request.method == "POST":
        try:
            # Guardamos los datos para el ticket antes de que el estado pase a 'Activa'
            ticket_datos = {
                'folio': inscripcion_id,
                'estudiante': contexto['nombre_alumno'],
                'materia': contexto['nombre_materia'],
                'monto': contexto['total_pagar']
            }

            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT InscripcionID, CursoID FROM dbo.Inscripciones WHERE EstudianteID = %s AND Estado = 'Pendiente'", [est_id])
                    items = cursor.fetchall()

                    for item in items:
                        ins_id = item[0]
                        cursor.execute("SELECT ISNULL(MAX(PagoID), 0) + 1 FROM dbo.Pagos")
                        nuevo_pago_id = cursor.fetchone()[0]

                        cursor.execute("""
                            INSERT INTO dbo.Pagos (PagoID, InscripcionID, Fecha_Pago, Metodo_Pago, Monto)
                            VALUES (%s, %s, GETDATE(), 'Tarjeta', (SELECT Costo FROM dbo.Cursos WHERE CursoID = %s))
                        """, [nuevo_pago_id, ins_id, item[1]])

                        cursor.execute("UPDATE dbo.Inscripciones SET Estado = 'Activa' WHERE InscripcionID = %s", [ins_id])

            # PASAMOS ticket_datos AL RENDER
            return render(request, 'pago_exitoso.html', ticket_datos)
        except Exception as e:
            contexto['error'] = f"Error: {e}"
            return render(request, 'pagar_colegiatura.html', contexto)

    return render(request, 'pagar_colegiatura.html', contexto)

from django.db import connection
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

@login_required
def perfil(request):
    # Obtenemos el correo del usuario que inició sesión
    correo_django = request.user.email
    
    with connection.cursor() as cursor:
        # Usamos LOWER para evitar problemas si un correo tiene mayúsculas
        cursor.execute("""
            SELECT EstudianteID, Nombre_Completo, Email, Telefono, Direccion 
            FROM dbo.Estudiantes 
            WHERE LOWER(Email) = LOWER(%s)
        """, [correo_django])
        row = cursor.fetchone()

    if row:
        # Armamos el diccionario EXACTAMENTE como lo pide tu HTML
        context = {
            'estudiante': {
                'EstudianteID': row[0],
                'Nombre_Completo': row[1],
                'Email': row[2],
                # Limpiamos los datos nulos para que no aparezca "None" en pantalla
                'Telefono': row[3] if row[3] and str(row[3]).strip() != 'None' else "No registrado",
                'Direccion': row[4] if row[4] and str(row[4]).strip() != 'None' else "No registrada",
            }
        }
    else:
        # Si no lo encuentra, esto te mostrará el error directamente en el perfil
        context = {
            'estudiante': {
                'Nombre_Completo': f"Error: El correo '{correo_django}' no está en la tabla Estudiantes",
                'EstudianteID': "N/A",
                'Email': correo_django,
                'Telefono': "Verificar base de datos",
                'Direccion': "Verificar base de datos"
            }
        }

    return render(request, 'perfil.html', context)