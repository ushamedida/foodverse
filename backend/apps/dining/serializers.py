from rest_framework import serializers

from .models import CelebrationBooking, CelebrationPackage, DiningTable, TableReservation


class DiningTableSerializer(serializers.ModelSerializer):
    zone_display = serializers.CharField(source='get_zone_display', read_only=True)
    scan_url = serializers.SerializerMethodField()

    class Meta:
        model = DiningTable
        fields = ['id', 'table_number', 'label', 'zone', 'zone_display', 'capacity', 'qr_token', 'scan_url', 'is_active']

    def get_scan_url(self, obj):
        return f'/dine/scan/{obj.qr_token}/'


class TableReservationSerializer(serializers.ModelSerializer):
    table_detail = DiningTableSerializer(source='table', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = TableReservation
        fields = [
            'id', 'booking_code', 'table', 'table_detail', 'reservation_date',
            'time_slot', 'guest_count', 'contact_name', 'contact_phone',
            'special_request', 'status', 'status_display', 'created_at',
        ]
        read_only_fields = ['id', 'booking_code', 'status', 'created_at']


class TableReservationCreateSerializer(serializers.Serializer):
    reservation_date = serializers.DateField()
    time_slot = serializers.CharField(max_length=20)
    guest_count = serializers.IntegerField(min_value=1, max_value=20)
    table_id = serializers.IntegerField(required=False, allow_null=True)
    zone = serializers.CharField(required=False, allow_blank=True, default='')
    contact_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    contact_phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    special_request = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')


class CelebrationPackageSerializer(serializers.ModelSerializer):
    occasion_display = serializers.CharField(source='get_occasion_type_display', read_only=True)

    class Meta:
        model = CelebrationPackage
        fields = [
            'id', 'name', 'slug', 'occasion_type', 'occasion_display',
            'description', 'base_price', 'max_guests',
            'decorations_included', 'cake_included', 'meal_arrangement',
        ]


class CelebrationBookingSerializer(serializers.ModelSerializer):
    package_detail = CelebrationPackageSerializer(source='package', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = CelebrationBooking
        fields = [
            'id', 'booking_code', 'package', 'package_detail', 'event_date',
            'event_time', 'guest_count', 'honoree_name', 'cake_message',
            'decoration_notes', 'contact_name', 'contact_phone',
            'package_price_snapshot', 'status', 'status_display', 'created_at',
        ]
        read_only_fields = ['id', 'booking_code', 'package_price_snapshot', 'status', 'created_at']
