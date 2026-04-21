from django import forms
from django.contrib.auth.models import User

class RegistroAlumnoForm(forms.ModelForm):
    # Definimos solo las carreras de sistemas
    CARRERAS = [
        ('ISIC', 'Ing. en Sistemas Computacionales'),
        ('IET', 'Ing. en Tecnologías de la Información'),
        ('ISOFT', 'Ing. en Software'),
    ]
    
    carrera = forms.ChoiceField(choices=CARRERAS, widget=forms.Select(attrs={'class': 'form-control'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}))

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'password']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej. martinez_diego'}),
            # ... agrega clases a los demás campos
        }