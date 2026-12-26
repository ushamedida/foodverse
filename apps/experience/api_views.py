from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.menu.models import MenuItem
from apps.menu.serializers import MenuItemListSerializer

from .models import ChatMessage, ChatSession, CustomizationGroup
from .serializers import (
    ChatMessageSerializer,
    CustomizationGroupSerializer,
    TasteProfileSerializer,
)
from .services import (
    generate_foodbot_reply,
    get_or_create_taste_profile,
    get_personalized_recommendations,
)


class TasteProfileAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        profile = get_or_create_taste_profile(request.user)
        return Response(TasteProfileSerializer(profile).data)

    def patch(self, request):
        profile = get_or_create_taste_profile(request.user)
        serializer = TasteProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class TasteProfileFavoriteToggleAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, item_id):
        profile = get_or_create_taste_profile(request.user)
        item = get_object_or_404(MenuItem, pk=item_id)
        if profile.favorite_items.filter(pk=item.pk).exists():
            profile.favorite_items.remove(item)
            favorited = False
        else:
            profile.favorite_items.add(item)
            favorited = True
        return Response({'ok': True, 'favorited': favorited, 'item_id': item.id})


class RecommendationsAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        recs = get_personalized_recommendations(request.user, limit=8)
        return Response([
            {
                'score': r['score'],
                'reasons': r['reasons'],
                'dish': MenuItemListSerializer(r['item']).data,
            }
            for r in recs
        ])


class BuildMyMealOptionsAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug):
        item = get_object_or_404(MenuItem, slug=slug)
        groups = item.customization_groups.filter(is_active=True).prefetch_related('options')
        return Response({
            'dish': item.name,
            'base_price': str(item.price),
            'customization_groups': CustomizationGroupSerializer(groups, many=True).data,
        })


class FoodBotChatAPIView(APIView):
    """Module 7: POST /api/v1/experience/foodbot/chat/"""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        user_text = str(request.data.get('message', '')).strip()
        if not user_text:
            return Response({'detail': 'Please enter a message for FoodBot.'}, status=status.HTTP_400_BAD_REQUEST)
        if len(user_text) > 500:
            return Response({'detail': 'Message too long (max 500 characters).'}, status=status.HTTP_400_BAD_REQUEST)

        # Ensure session
        if not request.session.session_key:
            request.session.create()
        session_id = request.data.get('session_id')
        chat_session = None
        if session_id:
            if request.user.is_authenticated:
                chat_session = ChatSession.objects.filter(pk=session_id, user=request.user).first()
            else:
                chat_session = ChatSession.objects.filter(pk=session_id, session_key=request.session.session_key).first()

        if not chat_session:
            chat_session = ChatSession.objects.create(
                user=request.user if request.user.is_authenticated else None,
                session_key=request.session.session_key or '',
                title=user_text[:60],
            )

        ChatMessage.objects.create(session=chat_session, sender=ChatMessage.Sender.USER, message=user_text)

        reply_text, rec_items = generate_foodbot_reply(user_text, user=request.user)
        bot_msg = ChatMessage.objects.create(
            session=chat_session,
            sender=ChatMessage.Sender.BOT,
            message=reply_text,
            recommended_items=rec_items,
        )

        return Response({
            'session_id': chat_session.id,
            'reply': ChatMessageSerializer(bot_msg).data,
        })
