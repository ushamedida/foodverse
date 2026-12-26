from datetime import date as dt_date

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import CelebrationBooking, CelebrationPackage, DiningTable, TableReservation
from .serializers import (
    CelebrationBookingSerializer,
    CelebrationPackageSerializer,
    DiningTableSerializer,
    TableReservationCreateSerializer,
    TableReservationSerializer,
)
from .services import create_celebration_booking, create_table_reservation, find_available_tables


class Scan2DineResolveAPIView(APIView):
    """Module 8: GET /api/v1/dining/tables/scan/<qr_token>/"""
    permission_classes = [permissions.AllowAny]

    def get(self, request, qr_token):
        table = get_object_or_404(DiningTable, qr_token=qr_token, is_active=True)
        return Response(DiningTableSerializer(table).data)


class AvailableTablesAPIView(APIView):
    """Module 9: GET /api/v1/dining/tablebook/availability/?date=YYYY-MM-DD&time_slot=7:00%20PM&guests=4"""
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        date_str = request.query_params.get('date') or timezone.localdate().isoformat()
        time_slot = request.query_params.get('time_slot', '7:00 PM')
        zone = request.query_params.get('zone', '')
        try:
            target_date = dt_date.fromisoformat(date_str)
            guests = int(request.query_params.get('guests', 2))
        except ValueError:
            return Response({'detail': 'Invalid date or guest count.'}, status=status.HTTP_400_BAD_REQUEST)

        tables = find_available_tables(target_date, time_slot, guests, zone)
        return Response({
            'date': target_date.isoformat(),
            'time_slot': time_slot,
            'guests': guests,
            'available_tables': DiningTableSerializer(tables, many=True).data,
        })


class TableReservationListCreateAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = TableReservation.objects.filter(user=request.user).select_related('table')
        return Response(TableReservationSerializer(qs, many=True).data)

    def post(self, request):
        serializer = TableReservationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        try:
            res = create_table_reservation(
                user=request.user,
                reservation_date=d['reservation_date'],
                time_slot=d['time_slot'],
                guest_count=d['guest_count'],
                table_id=d.get('table_id'),
                zone=d.get('zone', ''),
                contact_name=d.get('contact_name', ''),
                contact_phone=d.get('contact_phone', ''),
                special_request=d.get('special_request', ''),
            )
        except ValidationError as exc:
            return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(TableReservationSerializer(res).data, status=status.HTTP_201_CREATED)


class CelebrationPackageListAPIView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CelebrationPackageSerializer
    pagination_class = None
    queryset = CelebrationPackage.objects.filter(is_active=True)


class CelebrationBookingListCreateAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = CelebrationBooking.objects.filter(user=request.user).select_related('package')
        return Response(CelebrationBookingSerializer(qs, many=True).data)

    def post(self, request):
        pkg = get_object_or_404(CelebrationPackage, pk=request.data.get('package'), is_active=True)
        try:
            event_date = dt_date.fromisoformat(str(request.data.get('event_date', '')))
            guests = int(request.data.get('guest_count', 2))
        except ValueError:
            return Response({'detail': 'Provide valid event_date (YYYY-MM-DD) and guest_count.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            booking = create_celebration_booking(
                user=request.user,
                package=pkg,
                event_date=event_date,
                event_time=request.data.get('event_time', '7:00 PM'),
                guest_count=guests,
                honoree_name=request.data.get('honoree_name', ''),
                cake_message=request.data.get('cake_message', ''),
                decoration_notes=request.data.get('decoration_notes', ''),
                contact_name=request.data.get('contact_name', ''),
                contact_phone=request.data.get('contact_phone', ''),
            )
        except ValidationError as exc:
            return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CelebrationBookingSerializer(booking).data, status=status.HTTP_201_CREATED)
