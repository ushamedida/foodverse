# FOODVERSE Backend Overview

This document summarizes the Django project configuration, all 9 backend apps, database models/tables, business services, REST API endpoints (`/api/v1/`), seed commands, and Render + PostgreSQL deployment files.

---

## 1. Core Configuration (`config/`)
| File | Responsibility |
|---|---|
| `config/__init__.py` | Installs `PyMySQL` as `MySQLdb` fallback when `mysqlclient` is absent |
| `config/settings.py` | Configures installed apps, `AUTH_USER_MODEL = 'accounts.User'`, `dj_database_url` (PostgreSQL on Render via `DATABASE_URL`) with SQLite/MySQL fallbacks, DRF + SimpleJWT + throttling (`anon: 120/min`, `user: 300/min`), CORS, WhiteNoise static storage, security headers, and `SERVE_MEDIA` |
| `config/urls.py` | Mounts `/admin/`, all customer web apps, `/staff/`, `/api/v1/*` REST endpoints, and media serving |
| `config/wsgi.py`, `config/asgi.py` | WSGI (Gunicorn) and ASGI entrypoints |

---

## 2. Django Apps, Models & Database Tables

| App | Models (`models.py`) | DB Tables | Key Services / Modules |
|---|---|---|---|
| `apps.core` | `RestaurantSettings`, `Notification`, `FAQItem`, `SupportTicket` | `core_restaurant_settings`, `core_notifications`, `core_faq_items`, `core_support_tickets` | `context_processors.py`, `permissions.py` (`IsRestaurantStaff`, `IsOwnerOrStaff`), management commands (`seed_foodverse`, `seed_phase2`–`seed_phase5`, `seed_all`) |
| `apps.accounts` | `User`, `Address` | `accounts_users`, `accounts_addresses` | `forms.py` (`RegisterForm`, `ProfileUpdateForm`, `AddressForm`), JWT + Session auth (`RegisterAPIView`, `LoginAPIView`, `LogoutAPIView`, `AddressViewSet`) |
| `apps.menu` | `Category`, `MenuItem`, `Review` | `menu_categories`, `menu_items`, `menu_reviews` | `filters.py` (`MenuItemFilter`), atomic `recalculate_rating()` on review save/delete |
| `apps.orders` | `Cart`, `CartItem`, `Order`, `OrderItem`, `OrderStatusHistory`, `Payment` | `orders_carts`, `orders_cart_items`, `orders_orders`, `orders_order_items`, `orders_status_history`, `orders_payments` | `services.py`: `calculate_order_totals()`, `create_order_from_cart()`, `generate_sandbox_signature()`, `process_sandbox_payment()`, `transition_order_status()` |
| `apps.staff` | *(Uses models from `orders`, `menu`, `discovery`, `dining`, `core`)* | — | `views.py` (`@staff_required`), `api_views.py` (`IsRestaurantStaff`), `serializers.py` |
| `apps.discovery` | `FoodDNA`, `MysteryMealLog`, `FoodRescueListing`, `TimeSlot` | `menu_food_dna`, `discovery_mystery_logs`, `discovery_food_rescue`, `discovery_time_slots` | `services.py`: `pick_mystery_meal()`, `get_active_rescue_listings()`, `get_available_timeslots()`, `validate_timeslot_booking()`, `restore_rescue_stock_for_order()` |
| `apps.experience` | `TasteProfile`, `CustomizationGroup`, `CustomizationOption`, `ChatSession`, `ChatMessage` | `experience_taste_profiles`, `experience_customization_groups`, `experience_customization_options`, `experience_chat_sessions`, `experience_chat_messages` | `services.py`: `get_personalized_recommendations()`, `validate_and_compute_customizations()`, `generate_foodbot_reply()` |
| `apps.dining` | `DiningTable`, `TableReservation`, `CelebrationPackage`, `CelebrationBooking` | `dining_tables`, `dining_table_reservations`, `dining_celebration_packages`, `dining_celebration_bookings` | `services.py`: `find_available_tables()`, `create_table_reservation()`, `create_celebration_booking()` |
| `apps.loyalty` | `LoyaltyAccount`, `PointTransaction`, `Coupon`, `CouponUsage`, `MealPlan`, `UserMealSubscription`, `MealScheduleEntry` | `loyalty_accounts`, `loyalty_point_transactions`, `loyalty_coupons`, `loyalty_coupon_usages`, `loyalty_meal_plans`, `loyalty_user_subscriptions`, `loyalty_meal_schedule` | `services.py`: `validate_coupon_for_order()`, `validate_points_redemption()`, `debit_redeemed_points()`, `refund_points_for_order()`, `award_points_for_completed_order()`, `subscribe_to_meal_plan()`, `pause_meal_subscription()`, `resume_meal_subscription()` |

Full MySQL 8.0 reference DDL is maintained in `sql/schema_mysql.sql`.

---

## 3. Versioned REST API Endpoints (`/api/v1/`)

### Auth (`/api/v1/auth/`)
- `POST register/`, `POST login/`, `POST token/refresh/`, `POST logout/`
- `GET/PATCH me/`, `GET/POST/PATCH/DELETE addresses/`

### Core (`/api/v1/core/`)
- `GET restaurant/`, `GET faqs/`
- `GET notifications/`, `POST notifications/<id>/read/`, `POST notifications/read-all/`
- `GET/POST tickets/`

### Menu (`/api/v1/menu/`)
- `GET categories/`, `GET items/`, `GET items/<slug>/`, `GET/POST reviews/`

### Orders & Cart (`/api/v1/orders/`)
- `GET cart/`, `POST cart/items/`, `PATCH/DELETE cart/items/<id>/`
- `POST checkout/`, `GET ""` (list), `GET <order_number>/`
- `POST <order_number>/pay/verify/`, `POST <order_number>/cancel/`, `POST <order_number>/reorder/`

### Discovery (`/api/v1/discovery/`)
- `GET food-dna/<slug>/`
- `POST mystery-meal/pick/`, `GET mystery-meal/history/`
- `GET food-rescue/`, `POST food-rescue/<id>/claim/`
- `GET time2eat/slots/`

### Experience (`/api/v1/experience/`)
- `GET/PATCH taste-profile/`, `POST favorites/<item_id>/toggle/`, `GET recommendations/`
- `GET build-my-meal/<slug>/`
- `POST foodbot/chat/`

### Dining (`/api/v1/dining/`)
- `GET tables/scan/<qr_token>/`
- `GET tablebook/availability/`, `GET/POST tablebook/reservations/`
- `GET celebration-box/packages/`, `GET/POST celebration-box/bookings/`

### Loyalty (`/api/v1/loyalty/`)
- `GET rewards/`, `GET coupons/`, `POST coupons/validate/`
- `GET mealpass/plans/`, `GET/POST mealpass/subscriptions/`, `POST mealpass/subscriptions/<id>/toggle/`

### Staff (`/api/v1/staff/` — `IsRestaurantStaff` required)
- `GET orders/`, `POST orders/<order_number>/status/`, `PATCH menu/<id>/availability/`

*Postman v2.1 collection:* `docs/FOODVERSE_API.postman_collection.json`

---

## 4. Seed Commands & Deployment Files

### Management Commands (`apps/core/management/commands/`)
- `python manage.py seed_all` — runs `seed_foodverse`, `seed_phase2`, `seed_phase3`, `seed_phase4`, and `seed_phase5` idempotently.

### Render + PostgreSQL Deployment Files
| File | Purpose |
|---|---|
| `requirements.txt` | Includes Django, DRF, SimpleJWT, Pillow, PyMySQL, `gunicorn`, `whitenoise`, `dj-database-url`, `psycopg[binary]` |
| `render.yaml` | Render Blueprint provisioning PostgreSQL (`foodverse-db`) and web service (`foodverse`) with auto-generated `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, and `SERVE_MEDIA=True` |
| `build.sh` | Installs dependencies, runs `collectstatic --noinput`, `migrate --noinput`, and `seed_all` |
| `Procfile` | `release` (`migrate --noinput && seed_all`) and `web` (`gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120`) |
| `.env.example` | Reference environment variables for local MySQL/SQLite or cloud deployment |
