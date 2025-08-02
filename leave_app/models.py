from django.db import models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.models import User

class Employee(models.Model):
    # ... (Ton modèle Employee reste inchangé)
    user = models.OneToOneField(User, on_delete=models.CASCADE, verbose_name="Utilisateur")
    first_name = models.CharField(max_length=100, verbose_name="Prénom")
    last_name = models.CharField(max_length=100, verbose_name="Nom")
    employee_id = models.CharField(max_length=50, unique=True, verbose_name="ID Employé")
    email = models.EmailField(unique=True, verbose_name="Email")
    phone_number = models.CharField(max_length=20, blank=True, null=True, verbose_name="Numéro de Téléphone")
    date_of_hire = models.DateField(verbose_name="Date d'Embauche")
    position = models.CharField(max_length=100, verbose_name="Poste")
    department = models.CharField(max_length=100, verbose_name="Département")
    leave_balance = models.IntegerField(default=20, verbose_name="Solde de Congés")
    is_manager = models.BooleanField(default=False, verbose_name="Est Responsable")

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.employee_id})"

    class Meta:
        verbose_name = "Employé"
        verbose_name_plural = "Employés"
        ordering = ['last_name', 'first_name']


# Modèle pour représenter une Demande de Congé
class Leave(models.Model):
    # ... (Tes champs existants)
    LEAVE_TYPES = (
        ('VACATION', 'Congé Payé / Vacances'),
        ('SICK', 'Congé Maladie'),
        ('PERSONAL', 'Congé Personnel'),
        ('FAMILY', 'Congé Familial'),
        ('UNPAID', 'Congé Sans Solde'),
    )

    LEAVE_STATUSES = (
        ('PENDING', 'En attente'),
        ('APPROVED', 'Approuvé'),
        ('REJECTED', 'Rejeté'),
        ('CANCELLED', 'Annulé'),
    )

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='leaves', verbose_name="Employé")
    start_date = models.DateField(verbose_name="Date de Début")
    end_date = models.DateField(verbose_name="Date de Fin")
    leave_type = models.CharField(max_length=20, choices=LEAVE_TYPES, default='VACATION', verbose_name="Type de Congé")
    reason = models.TextField(blank=True, null=True, verbose_name="Raison")
    status = models.CharField(max_length=20, choices=LEAVE_STATUSES, default='PENDING', verbose_name="Statut")
    requested_at = models.DateTimeField(auto_now_add=True, verbose_name="Demandé le")
    approved_rejected_at = models.DateTimeField(blank=True, null=True, verbose_name="Approuvé/Rejeté le")
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_leaves', verbose_name="Approuvé par")
    manager_comments = models.TextField(blank=True, null=True, verbose_name="Commentaires du Responsable")


    def clean(self):
        # Ne valide que si toutes les infos nécessaires sont disponibles
        if not self.start_date or not self.end_date:
            return

        # On évite d'accéder à self.employee s’il n’est pas encore défini
        if not hasattr(self, 'employee') or self.employee is None:
            return

        # Vérifie si un congé existant se superpose pour le même employé
        existing = Leave.objects.filter(
            employee=self.employee,
            start_date=self.start_date,
            end_date=self.end_date,
            leave_type=self.leave_type
        ).exclude(pk=self.pk)  # Exclut la demande actuelle lors de la modification

        if existing.exists():
            raise ValidationError(_("Une demande de congé pour cette période existe déjà."))


    def save(self, *args, **kwargs):
        # Appelle clean() avant de sauvegarder pour exécuter la validation
        self.clean()
        super().save(*args, **kwargs)

    # ... (Le reste de ton modèle Leave)
    @property
    def duration_days(self):
        return (self.end_date - self.start_date).days + 1

    def __str__(self):
        return f"Congé de {self.employee.first_name} {self.employee.last_name} du {self.start_date} au {self.end_date} ({self.status})"

    class Meta:
        verbose_name = "Demande de Congé"
        verbose_name_plural = "Demandes de Congé"
        ordering = ['-requested_at']