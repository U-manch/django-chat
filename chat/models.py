from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


class Room(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='created_rooms'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Message(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='messages')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField(blank=True)
    file = models.FileField(upload_to='chat_files/', blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']

    def to_dict(self):                                          
        avatar_url = None                                       
        if hasattr(self.user, 'profile') and self.user.profile.avatar:
            avatar_url = self.user.profile.avatar.url
        return {
            "id": self.id,
            "user": self.user.username,
            "content": self.content,
            "timestamp": self.timestamp.strftime("%H:%M"),
            "file_url": self.file.url if self.file else None,
            "file_name": self.file.name.split('/')[-1] if self.file else None,
            "avatar_url": avatar_url,
        }


class RoomMembership(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    room = models.ForeignKey(Room, on_delete=models.CASCADE)
    last_read = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'room')

    def unread_count(self):
        return Message.objects.filter(
            room=self.room,
            timestamp__gt=self.last_read
        ).exclude(user=self.user).count()


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    bio = models.CharField(max_length=160, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username}'s profile"

    def get_avatar_url(self):
        if self.avatar:
            return self.avatar.url
        return None


# Auto-create profile when user registers
@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)


@receiver(post_save, sender=User)
def save_profile(sender, instance, **kwargs):
    if hasattr(instance, 'profile'):
        instance.profile.save()
        
class DirectMessage(models.Model):
    # Always store users in consistent order (alphabetical by id)
    # so user1=5,user2=8 and user1=8,user2=5 are the SAME conversation
    sender = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='sent_dms'
    )
    recipient = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='received_dms'
    )
    content = models.TextField(blank=True)
    file = models.FileField(upload_to='dm_files/', blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)  # ✅ read receipts!

    class Meta:
        ordering = ['timestamp']

    def to_dict(self):
        avatar_url = None
        if hasattr(self.sender, 'profile') and self.sender.profile.avatar:
            avatar_url = self.sender.profile.avatar.url
        return {
            'id': self.id,
            'sender': self.sender.username,
            'content': self.content,
            'timestamp': self.timestamp.strftime('%H:%M'),
            'file_url': self.file.url if self.file else None,
            'file_name': self.file.name.split('/')[-1] if self.file else None,
            'avatar_url': avatar_url,
            'is_read': self.is_read,
        }

    @staticmethod
    def get_room_name(user1_id, user2_id):
        # ✅ Always same room name regardless of who initiates
        ids = sorted([user1_id, user2_id])
        return f"dm_{ids[0]}_{ids[1]}"