import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer


class RestaurantConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.slug = self.scope["url_route"]["kwargs"]["slug"]
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        allowed = await self._user_can_access(user, self.slug)
        if not allowed:
            await self.close(code=4003)
            return

        self.group_name = f"restaurant_{self.slug}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    @database_sync_to_async
    def _user_can_access(self, user, slug):
        if user.is_superuser:
            return True
        if hasattr(user, "staff_profile"):
            return user.staff_profile.restaurant.slug == slug
        return False

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def restaurant_event(self, event):
        await self.send(text_data=json.dumps(event["payload"]))
