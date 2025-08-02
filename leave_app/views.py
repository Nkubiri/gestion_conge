from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.core.exceptions import ValidationError # <-- AJOUTE CET IMPORT
from .models import Employee, Leave
from .forms import LeaveRequestForm, CustomUserCreationForm
from django.utils import timezone

# Fonction utilitaire pour vérifier si l'utilisateur est un responsable
def is_manager_check(user):
    try:
        return user.is_authenticated and user.employee.is_manager
    except Employee.DoesNotExist:
        return False

# Vue pour la page d'accueil
def home_view(request):
    return render(request, 'home.html')

# Vue pour l'inscription d'un nouvel utilisateur/employé
def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            user.email = form.cleaned_data.get('email')
            user.save()

            Employee.objects.create(
                user=user,
                first_name=form.cleaned_data.get('first_name'),
                last_name=form.cleaned_data.get('last_name'),
                employee_id=f'EMP-{user.id}',
                email=form.cleaned_data.get('email'),
                date_of_hire=timezone.now().date(),
                position='Personnel',
                department='Général'
            )
            login(request, user)
            messages.success(request, "Votre compte a été créé et vous êtes connecté(e) !")
            return redirect('home')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"Erreur sur le champ '{field}': {error}")
    else:
        form = CustomUserCreationForm()
    return render(request, 'registration/register.html', {'form': form})

# Vue pour la connexion
def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, "Vous êtes maintenant connecté(e) !")
            return redirect('home')
        else:
            messages.error(request, "Nom d'utilisateur ou mot de passe incorrect.")
    else:
        form = AuthenticationForm()
    return render(request, 'registration/login.html', {'form': form})

# Vue pour la déconnexion
@login_required
def logout_view(request):
    logout(request)
    messages.info(request, "Vous avez été déconnecté(e).")
    return redirect('home')

@login_required
def request_leave_view(request):
    try:
        employee = request.user.employee
    except Employee.DoesNotExist:
        messages.error(request, "Votre profil employé n'a pas été trouvé. Veuillez contacter l'administrateur.")
        return redirect('home')

    if request.method == 'POST':
        form = LeaveRequestForm(request.POST)
        if form.is_valid():
            leave = form.save(commit=False)
            leave.employee = employee
            leave.status = 'PENDING'

            try:
                leave.full_clean()  # Exécute la méthode clean() + les validations du modèle
                leave.save()
                messages.success(request, "Votre demande de congé a été soumise avec succès.")
                return redirect('my_leaves')

            except ValidationError as e:
                # e.message peut être une string ou une liste — on affiche tout
                for field, errors in e.message_dict.items():
                    for error in errors:
                        form.add_error(field if field != '__all__' else None, error)
                messages.error(request, "Erreur lors de la soumission : veuillez corriger le formulaire.")

        else:
            messages.error(request, "Veuillez corriger les erreurs dans le formulaire.")
    else:
        form = LeaveRequestForm()

    context = {
        'form': form,
        'employee_leave_balance': employee.leave_balance
    }
    return render(request, 'leave_app/request_leave.html', context)

# Vue pour afficher les congés de l'utilisateur connecté
@login_required
def my_leaves_view(request):
    try:
        employee = request.user.employee
    except Employee.DoesNotExist:
        messages.error(request, "Votre profil employé n'a pas été trouvé. Veuillez contacter l'administrateur.")
        return redirect('home')

    my_leaves = Leave.objects.filter(employee=employee).order_by('-requested_at')

    context = {
        'my_leaves': my_leaves,
        'employee_leave_balance': employee.leave_balance
    }
    return render(request, 'leave_app/my_leaves.html', context)

# Vue pour lister les congés à approuver (pour les responsables)
@login_required
@user_passes_test(is_manager_check, login_url='home')
def leaves_to_approve_view(request):
    pending_leaves = Leave.objects.filter(status='PENDING').order_by('requested_at')

    context = {
        'pending_leaves': pending_leaves
    }
    return render(request, 'leave_app/leaves_to_approve.html', context)

# Vue pour approuver ou rejeter un congé spécifique
@login_required
@user_passes_test(is_manager_check, login_url='home')
def manage_leave_view(request, pk):
    leave = get_object_or_404(Leave, pk=pk)

    if request.method == 'POST':
        action = request.POST.get('action')
        manager_comments = request.POST.get('manager_comments', '')

        if action == 'approve':
            leave.status = 'APPROVED'
            leave.approved_by = request.user
            leave.approved_rejected_at = timezone.now()
            leave.manager_comments = manager_comments
            
            # Utilisation de save() qui inclut la validation du modèle
            # Bien que peu probable ici, c'est une bonne pratique
            leave.save()

            if leave.leave_type in ['VACATION', 'PERSONAL', 'FAMILY']:
                employee = leave.employee
                if employee.leave_balance >= leave.duration_days:
                    employee.leave_balance -= leave.duration_days
                    employee.save()
                    messages.success(request, f"Le congé de {leave.employee.first_name} {leave.employee.last_name} a été approuvé et {leave.duration_days} jours ont été déduits de son solde.")
                else:
                    messages.warning(request, f"Le congé a été approuvé, mais le solde de {leave.employee.first_name} {leave.employee.last_name} est insuffisant ({employee.leave_balance} jours restants).")
            else:
                messages.success(request, f"Le congé de {leave.employee.first_name} {leave.employee.last_name} a été approuvé.")

        elif action == 'reject':
            leave.status = 'REJECTED'
            leave.approved_by = request.user
            leave.approved_rejected_at = timezone.now()
            leave.manager_comments = manager_comments
            leave.save()
            messages.info(request, f"Le congé de {leave.employee.first_name} {leave.employee.last_name} a été rejeté.")
        else:
            messages.error(request, "Action non valide.")

        return redirect('leaves_to_approve')

    context = {
        'leave': leave
    }
    return render(request, 'leave_app/manage_leave.html', context)

# Vue pour afficher tous les congés des employés (pour les responsables)
@login_required
@user_passes_test(is_manager_check, login_url='home')
def all_employees_leaves_view(request):
    all_leaves = Leave.objects.all().order_by('-requested_at')

    context = {
        'all_leaves': all_leaves
    }
    return render(request, 'leave_app/all_employees_leaves.html', context)

# Vue pour modifier un congé (pour les responsables)
@login_required
@user_passes_test(is_manager_check, login_url='home')
def edit_leave_view(request, pk):
    leave = get_object_or_404(Leave, pk=pk)

    if request.method == 'POST':
        form = LeaveRequestForm(request.POST, instance=leave)
        if form.is_valid():
            try:
                # Sauvegarde les modifications. Le .save() appellera la validation du modèle.
                form.save() 
                messages.success(request, "Le congé a été modifié avec succès.")
                return redirect('all_employees_leaves')
            except ValidationError as e:
                messages.error(request, e.message)
                form.add_error(None, e.message)
        else:
            messages.error(request, "Veuillez corriger les erreurs dans le formulaire.")
    else:
        form = LeaveRequestForm(instance=leave)

    context = {
        'form': form,
        'leave': leave,
    }
    return render(request, 'leave_app/edit_leave.html', context)

# Vue pour supprimer un congé (pour les responsables)
@login_required
@user_passes_test(is_manager_check, login_url='home')
def delete_leave_view(request, pk):
    leave = get_object_or_404(Leave, pk=pk)

    if request.method == 'POST':
        leave.delete()
        messages.success(request, "Le congé a été supprimé avec succès.")
        return redirect('all_employees_leaves')

    context = {
        'leave': leave
    }
    return render(request, 'leave_app/confirm_delete_leave.html', context)