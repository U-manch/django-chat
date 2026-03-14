from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.contrib.auth.models import User 
from django.utils import timezone
from django.utils.text import slugify
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from .models import Room, RoomMembership, Message, Profile, DirectMessage
from .forms import RegisterForm
from django.views.decorators.csrf import csrf_exempt
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count
from django.db.models.functions import TruncDate


def register(request):
    if request.user.is_authenticated:
        return redirect('index')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('index')
    else:
        form = RegisterForm()
    return render(request, 'registration/register.html', {'form': form})


@login_required
def index(request):
    rooms = Room.objects.all()
    room_data = []
    for room in rooms:
        membership, _ = RoomMembership.objects.get_or_create(
            user=request.user, room=room
        )
        room_data.append({
            'room': room,
            'unread': membership.unread_count()
        })
    return render(request, 'chat/index.html', {'room_data': room_data})


@login_required
def room(request, slug):
    current_room = get_object_or_404(Room, slug=slug)
    rooms = Room.objects.all()

    membership, _ = RoomMembership.objects.get_or_create(
        user=request.user, room=current_room
    )
    RoomMembership.objects.filter(pk=membership.pk).update(
        last_read=timezone.now()
    )

    room_data = []
    for r in rooms:
        m, _ = RoomMembership.objects.get_or_create(user=request.user, room=r)
        room_data.append({
            'room': r,
            'unread': m.unread_count()
        })

    return render(request, 'chat/room.html', {
        'current_room': current_room,
        'room_data': room_data,
    })


@login_required
@require_POST
def mark_read(request, slug):
    room = get_object_or_404(Room, slug=slug)
    membership, _ = RoomMembership.objects.get_or_create(
        user=request.user, room=room
    )
    RoomMembership.objects.filter(pk=membership.pk).update(
        last_read=timezone.now()
    )
    return JsonResponse({'status': 'ok'})


@login_required
def create_room(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()

        def error_response(msg):
            rooms = Room.objects.all()
            room_data = []
            for room in rooms:
                m, _ = RoomMembership.objects.get_or_create(
                    user=request.user, room=room
                )
                room_data.append({'room': room, 'unread': m.unread_count()})
            return render(request, 'chat/index.html', {
                'room_data': room_data,
                'error': msg
            })

        if not name or len(name) < 3:
            return error_response('Room name must be at least 3 characters!')

        slug = slugify(name)

        if Room.objects.filter(slug=slug).exists():
            return error_response(f'Room "{name}" already exists!')

        room = Room.objects.create(name=name, slug=slug, created_by=request.user)
        RoomMembership.objects.create(user=request.user, room=room)
        return redirect('room', slug=slug)

    return redirect('index')

@login_required
@require_POST
def delete_room(request, slug):
    room = get_object_or_404(Room, slug=slug)

    # ✅ Only creator can delete
    if room.created_by != request.user:
        return JsonResponse({'error': 'Not authorized'}, status=403)

    room.delete()  # cascades to messages + memberships
    return redirect('index')


@login_required
def search(request):
    query = request.GET.get('q', '').strip()
    results = []
    if query:
        results = Message.objects.filter(
            content__icontains=query
        ).select_related('user', 'room').order_by('-timestamp')[:50]
    return render(request, 'chat/search.html', {
        'query': query,
        'results': results,
    })
    
@login_required
@require_POST
def upload_file(request, slug):
    room = get_object_or_404(Room, slug=slug)
    uploaded_file = request.FILES.get('file')

    if not uploaded_file:
        return JsonResponse({'error': 'No file'}, status=400)

    # 10MB limit
    if uploaded_file.size > 10 * 1024 * 1024:
        return JsonResponse({'error': 'File too large (max 10MB)'}, status=400)

    msg = Message.objects.create(
        room=room,
        user=request.user,
        content='',
        file=uploaded_file
    )

    return JsonResponse({
        'status': 'ok',
        'message': msg.to_dict()
    })
    
@login_required
def profile(request, username=None):
    if username:
        profile_user = get_object_or_404(User, username=username)
    else:
        profile_user = request.user

    user_profile, _ = Profile.objects.get_or_create(user=profile_user)
    message_count = Message.objects.filter(user=profile_user).count()
    rooms_count = RoomMembership.objects.filter(user=profile_user).count()

    return render(request, 'chat/profile.html', {
        'profile_user': profile_user,
        'user_profile': user_profile,
        'message_count': message_count,
        'rooms_count': rooms_count,
        'is_own_profile': profile_user == request.user,
    })


@login_required
@require_POST
def update_profile(request):
    user_profile, _ = Profile.objects.get_or_create(user=request.user)

    # Update bio
    bio = request.POST.get('bio', '').strip()
    if len(bio) <= 160:
        user_profile.bio = bio

    # Update avatar
    if 'avatar' in request.FILES:
        avatar = request.FILES['avatar']
        # Only allow images
        if avatar.content_type.startswith('image/'):
            # Delete old avatar
            if user_profile.avatar:
                user_profile.avatar.delete(save=False)
            user_profile.avatar = avatar

    user_profile.save()
    return redirect('profile_own')

@staff_member_required  # ✅ only superusers/staff can access
def dashboard(request):
    # ── Overview stats ──────────────────────────
    total_users    = User.objects.count()
    total_messages = Message.objects.count()
    total_rooms    = Room.objects.count()

    # Active users = sent a message in last 7 days
    from datetime import timedelta
    week_ago = timezone.now() - timedelta(days=7)
    active_users = User.objects.filter(
        message__timestamp__gte=week_ago
    ).distinct().count()

    # ── Messages per room ────────────────────────
    rooms_stats = Room.objects.annotate(
        msg_count=Count('messages')
    ).order_by('-msg_count')

    # ── Messages per day (last 14 days) ─────────
    two_weeks_ago = timezone.now() - timedelta(days=14)
    messages_per_day = Message.objects.filter(
        timestamp__gte=two_weeks_ago
    ).annotate(
        date=TruncDate('timestamp')
    ).values('date').annotate(
        count=Count('id')
    ).order_by('date')

    # ── Top users by message count ───────────────
    top_users = User.objects.annotate(
        msg_count=Count('message')
    ).order_by('-msg_count')[:10]

    # ── Recent messages ──────────────────────────
    recent_messages = Message.objects.select_related(
        'user', 'room'
    ).order_by('-timestamp')[:20]

    # ── New users this week ──────────────────────
    new_users = User.objects.filter(
        date_joined__gte=week_ago
    ).order_by('-date_joined')

    return render(request, 'chat/dashboard.html', {
        'total_users':      total_users,
        'total_messages':   total_messages,
        'total_rooms':      total_rooms,
        'active_users':     active_users,
        'rooms_stats':      rooms_stats,
        'messages_per_day': list(messages_per_day),
        'top_users':        top_users,
        'recent_messages':  recent_messages,
        'new_users':        new_users,
    })
    
@login_required
def dm(request, username):
    other_user = get_object_or_404(User, username=username)

    # Can't DM yourself
    if other_user == request.user:
        return redirect('index')

    other_profile, _ = Profile.objects.get_or_create(user=other_user)

    return render(request, 'chat/dm.html', {
        'other_user': other_user,
        'other_profile': other_profile,
    })


@login_required
def dm_list(request):
    # Get all users who have DM'd with current user
    from django.db.models import Q, Max

    conversations = DirectMessage.objects.filter(
        Q(sender=request.user) | Q(recipient=request.user)
    ).values(
        'sender', 'recipient'
    ).annotate(
        last_message=Max('timestamp')
    ).order_by('-last_message')

    # Build unique conversation list
    seen = set()
    dm_conversations = []

    for conv in conversations:
        other_id = conv['recipient'] if conv['sender'] == request.user.id else conv['sender']
        if other_id in seen:
            continue
        seen.add(other_id)

        try:
            other_user = User.objects.get(id=other_id)
            other_profile, _ = Profile.objects.get_or_create(user=other_user)

            # Count unread
            unread = DirectMessage.objects.filter(
                sender=other_user,
                recipient=request.user,
                is_read=False
            ).count()

            # Get last message
            last_msg = DirectMessage.objects.filter(
                Q(sender=request.user, recipient=other_user) |
                Q(sender=other_user, recipient=request.user)
            ).order_by('-timestamp').first()

            dm_conversations.append({
                'user': other_user,
                'profile': other_profile,
                'unread': unread,
                'last_msg': last_msg,
            })
        except User.DoesNotExist:
            continue

    return render(request, 'chat/dm_list.html', {
        'dm_conversations': dm_conversations,
    })