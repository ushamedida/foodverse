from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import AddressForm, ProfileUpdateForm, RegisterForm
from .models import Address, User


def register_view(request):
    if request.user.is_authenticated:
        return redirect('core:home')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.role = User.Role.CUSTOMER
            user.save()
            login(request, user)
            messages.success(request, f'Welcome to FOODVERSE, {user.first_name or user.username}!')
            return redirect('menu:menu_list')
    else:
        form = RegisterForm()

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('staff:dashboard' if request.user.is_restaurant_staff else 'core:home')

    next_url = request.GET.get('next') or request.POST.get('next') or ''
    if request.method == 'POST':
        identifier = request.POST.get('identifier', '').strip()
        password = request.POST.get('password', '')
        username = identifier
        if '@' in identifier:
            found = User.objects.filter(email__iexact=identifier).first()
            if found:
                username = found.username

        user = authenticate(request, username=username, password=password)
        if user is not None and user.is_active:
            login(request, user)
            messages.success(request, f'Welcome back, {user.first_name or user.username}!')
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            if user.is_restaurant_staff:
                return redirect('staff:dashboard')
            return redirect('core:home')
        messages.error(request, 'Invalid email/username or password.')

    return render(request, 'accounts/login.html', {'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('core:home')


@login_required
def profile_view(request):
    if request.method == 'POST' and request.POST.get('form_type') == 'profile':
        profile_form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
        address_form = AddressForm()
        if profile_form.is_valid():
            profile_form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('accounts:profile')
    elif request.method == 'POST' and request.POST.get('form_type') == 'address':
        profile_form = ProfileUpdateForm(instance=request.user)
        address_form = AddressForm(request.POST)
        if address_form.is_valid():
            addr = address_form.save(commit=False)
            addr.user = request.user
            addr.save()
            messages.success(request, 'Delivery address saved.')
            return redirect('accounts:profile')
    else:
        profile_form = ProfileUpdateForm(instance=request.user)
        address_form = AddressForm(initial={
            'recipient_name': request.user.get_full_name() or request.user.username,
            'phone': request.user.phone,
        })

    addresses = request.user.addresses.all()
    recent_orders_count = request.user.orders.count()

    return render(request, 'accounts/profile.html', {
        'profile_form': profile_form,
        'address_form': address_form,
        'addresses': addresses,
        'recent_orders_count': recent_orders_count,
    })


@login_required
@require_POST
def set_default_address(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    addr.is_default = True
    addr.save()
    messages.success(request, f'"{addr.label}" address set as default.')
    return redirect('accounts:profile')


@login_required
@require_POST
def delete_address(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    addr.delete()
    messages.info(request, 'Address removed.')
    return redirect('accounts:profile')
