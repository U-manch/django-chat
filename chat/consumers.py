import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import Room, Message, DirectMessage

logger = logging.getLogger(__name__)

online_users: dict[str, set] = {}

class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.room_slug = self.scope["url_route"]["kwargs"]["room_slug"]
        self.room_group = f"chat_{self.room_slug}"
        self.user = self.scope["user"]

        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        self.username = self.user.username

        await self.channel_layer.group_add(self.room_group, self.channel_name)
        await self.accept()

        online_users.setdefault(self.room_slug, set()).add(self.username)

        messages = await self.get_history()
        await self.send(text_data=json.dumps({
            "type": "history",
            "messages": messages
        }))

        await self.channel_layer.group_send(self.room_group, {
            "type": "online_users_update",
            "users": list(online_users.get(self.room_slug, [])),
        })

        logger.info(f"CONNECT: {self.username} → {self.room_slug}")

    async def disconnect(self, close_code):
        if hasattr(self, 'username'):
            online_users.get(self.room_slug, set()).discard(self.username)
            await self.channel_layer.group_send(self.room_group, {
                "type": "online_users_update",
                "users": list(online_users.get(self.room_slug, [])),
            })
            await self.channel_layer.group_discard(self.room_group, self.channel_name)
            logger.info(f"DISCONNECT: {self.username}")

    async def receive(self, text_data):
        data = json.loads(text_data)
        msg_type = data.get("type")

        if msg_type == "message":
            content = data.get("content", "").strip()
            if content:
                msg = await self.save_message(content)
                await self.channel_layer.group_send(self.room_group, {
                    "type": "chat_message",
                    "message": msg,
                })

        elif msg_type == "typing":
            await self.channel_layer.group_send(self.room_group, {
                "type": "typing_indicator",
                "username": self.username,
                "is_typing": data.get("is_typing", False),
            })

        elif msg_type == "file_message":
            # Never relay what the browser sent: load the saved upload instead
            msg = await self.get_file_message(data.get("message", {}).get("id"))
            if msg:
                await self.channel_layer.group_send(self.room_group, {
                    "type": "chat_message",
                    "message": msg,
                })

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            "type": "message",
            "message": event["message"],
        }))

    async def typing_indicator(self, event):
        if event["username"] != self.username:
            await self.send(text_data=json.dumps({
                "type": "typing",
                "username": event["username"],
                "is_typing": event["is_typing"],
            }))

    async def online_users_update(self, event):
        await self.send(text_data=json.dumps({
            "type": "online_users",
            "users": event["users"],
        }))

    @database_sync_to_async
    def get_history(self, limit=50):
        room = Room.objects.get(slug=self.room_slug)
        return [m.to_dict() for m in room.messages.select_related("user").order_by("-timestamp")[:limit][::-1]]

    @database_sync_to_async
    def get_file_message(self, message_id):
        if not isinstance(message_id, int):
            return None
        msg = Message.objects.filter(
            id=message_id, room__slug=self.room_slug, user=self.user
        ).exclude(file="").exclude(file=None).first()
        return msg.to_dict() if msg else None

    @database_sync_to_async
    def save_message(self, content):
        room = Room.objects.get(slug=self.room_slug)
        msg = Message.objects.create(room=room, user=self.user, content=content)
        return msg.to_dict()
    
class DMConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.user = self.scope["user"]

        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        # Get the other user
        other_username = self.scope["url_route"]["kwargs"]["username"]
        try:
            self.other_user = await self.get_user(other_username)
        except Exception:
            await self.close(code=4004)
            return

        # Consistent room name for both users
        self.room_name = DirectMessage.get_room_name(
            self.user.id, self.other_user.id
        )

        await self.channel_layer.group_add(self.room_name, self.channel_name)
        await self.accept()

        # Mark messages as read
        await self.mark_messages_read()

        # Send history
        messages = await self.get_dm_history()
        await self.send(text_data=json.dumps({
            "type": "history",
            "messages": messages
        }))

        logger.info(f"DM CONNECT: {self.user.username} ↔ {other_username}")

    async def disconnect(self, close_code):
        if hasattr(self, 'room_name'):
            await self.channel_layer.group_discard(self.room_name, self.channel_name)

    async def receive(self, text_data):
        data = json.loads(text_data)
        msg_type = data.get("type")

        if msg_type == "message":
            content = data.get("content", "").strip()
            if content:
                msg = await self.save_dm(content)
                await self.channel_layer.group_send(self.room_name, {
                    "type": "dm_message",
                    "message": msg,
                })

        elif msg_type == "typing":
            await self.channel_layer.group_send(self.room_name, {
                "type": "dm_typing",
                "username": self.user.username,
                "is_typing": data.get("is_typing", False),
            })

    async def dm_message(self, event):
        await self.send(text_data=json.dumps({
            "type": "message",
            "message": event["message"],
        }))

    async def dm_typing(self, event):
        if event["username"] != self.user.username:
            await self.send(text_data=json.dumps({
                "type": "typing",
                "username": event["username"],
                "is_typing": event["is_typing"],
            }))

    @database_sync_to_async
    def get_user(self, username):
        from django.contrib.auth.models import User
        return User.objects.get(username=username)

    @database_sync_to_async
    def get_dm_history(self, limit=50):
        from django.contrib.auth.models import User
        msgs = DirectMessage.objects.filter(
            sender__in=[self.user, self.other_user],
            recipient__in=[self.user, self.other_user]
        ).select_related('sender', 'recipient').order_by('-timestamp')[:limit]
        return [m.to_dict() for m in reversed(list(msgs))]

    @database_sync_to_async
    def save_dm(self, content):
        msg = DirectMessage.objects.create(
            sender=self.user,
            recipient=self.other_user,
            content=content
        )
        return msg.to_dict()

    @database_sync_to_async
    def mark_messages_read(self):
        DirectMessage.objects.filter(
            sender=self.other_user,
            recipient=self.user,
            is_read=False
        ).update(is_read=True)