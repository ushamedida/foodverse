# FOODVERSE

> **Your Restaurant. Your Food. Your Experience.**

A complete, production-ready **Single-Restaurant Smart Food Ordering Web Application** built with **Django, Django REST Framework (DRF), MySQL, HTML5, CSS3, JavaScript (ES6+), and Bootstrap 5**. Unlike multi-vendor aggregators (Swiggy/Zomato), FOODVERSE gives a single flagship restaurant its own branded mobile-first platform, a secure staff order-processing console, and a versioned JWT REST API (`/api/v1/`) ready to power a future Android app.

---

## Features & All 12 Smart Modules

### Core Platform
- **Auth & Profile:** Registration (forces `CUSTOMER` role), Login (email/username), Logout with JWT blacklist, Profile management & multiple saved delivery addresses.
- **Home & Dynamic Menu:** Branded single-restaurant storefront, category browsing, search & advanced multi-filter (dietary `VEG`/`NON_VEG`/`VEGAN`/`EGG`, spice level, price range, availability, sorting).
- **Cart & Server-Validated Checkout:** Persistent cart, AJAX add-to-cart toasts, Delivery / Self-Pickup / Scan2Dine Dine-In modes, atomic server-side computation of GST (5%), delivery fee (free above ₹499), coupons, RewardLoop point redemptions, and BuildMyMeal add-ons.
- **Payment Sandbox:** Mock / Razorpay test mode with server-side HMAC-SHA256 signature verification, simulated success/failure UI, and Cash on Delivery fallback.
- **Live Order Tracking & History:** 6-stage stepper (`Placed → Confirmed → Preparing → Ready → Out for Delivery → Completed`), auto-polling status updates, cancel (while `PLACED`), reorder, ratings & verified reviews.
- **Notifications & Help Center:** In-app notification center, categorized FAQs, and customer support tickets linked to orders.
- **Staff Order-Processing Console (`/staff/`):** Secure staff-only dashboard to accept/reject orders, advance kitchen statuses, pause/resume ordering, toggle dish stock, manage **FoodRescue** surplus stock, handle **TableBook** & **CelebrationBox** bookings, view **Scan2Dine** QR codes, and reply to support tickets.

### The 12 Smart Modules
| # | Category | Module | Highlights | URL |
|---|---|---|---|---|
| 1 | Discovery | **FoodDNA** | Ingredients, macros, calories, allergens, cooking method & oil type | `/menu/<slug>/` |
| 2 | Discovery | **MysteryMeal** | Surprise dish picker by budget, dietary, spice & category | `/discovery/mystery-meal/` |
| 3 | Discovery | **FoodRescue** | Discounted surplus batches, live countdown & atomic stock lock/restore | `/discovery/food-rescue/` |
| 4 | Discovery | **Time2Eat** | Advance delivery/pickup slots (up to 7 days) with capacity & Ready alert | `/discovery/time2eat/` |
| 5 | Experience | **TasteProfile** | Saved favorites, spice/budget prefs & FoodDNA allergen-aware recs | `/experience/taste-profile/` |
| 6 | Experience | **BuildMyMeal** | Custom portions, spice levels & add-ons with server-verified pricing | `/menu/<slug>/` |
| 7 | Experience | **FoodBot** | Floating AI chat widget & full page powered by live menu & FoodDNA | `/experience/foodbot/` |
| 8 | Dine-In | **Scan2Dine** | Printable table QR codes activating zero-fee dine-in checkout | `/dine/scan2dine/` |
| 9 | Dine-In | **TableBook** | Live table availability by date/slot/zone & double-booking lock | `/dine/tablebook/` |
| 10 | Dine-In | **CelebrationBox** | Birthday/anniversary/romantic packages with decor, cake & meals | `/dine/celebration-box/` |
| 11 | Loyalty | **RewardLoop** | Bronze/Silver/Gold/Platinum tiers, points ledger, coupons & redemption | `/loyalty/rewards/` |
| 12 | Loyalty | **MealPass** | Weekly & monthly meal subscriptions with pause/resume rescheduling | `/loyalty/mealpass/` |

---

## Project Architecture

```text
restaurant_project/
├── manage.py
├── requirements.txt
├── .env.example                 # MySQL 8.0 template (copy to .env)
├── config/                      # Django settings (DRF, JWT, CORS, MySQL, security), root URLs
├── apps/
│   ├── core/                    # RestaurantSettings, Notifications, FAQs, SupportTickets, seed commands
│   ├── accounts/                # Custom User, Addresses, Session + JWT Auth APIs
│   ├── menu/                    # Categories, MenuItems, Filters, Reviews
│   ├── orders/                  # Cart, Orders, Payments, atomic checkout & status state machine
│   ├── staff/                   # Secure staff order, stock, FoodRescue, bookings & ticket console
│   ├── discovery/               # Phase 2: FoodDNA, MysteryMeal, FoodRescue, Time2Eat
│   ├── experience/              # Phase 3: TasteProfile, BuildMyMeal, FoodBot
│   ├── dining/                  # Phase 4: Scan2Dine, TableBook, CelebrationBox
│   └── loyalty/                 # Phase 5: RewardLoop, Coupons, MealPass
├── sql/schema_mysql.sql         # Full normalized MySQL 8.0 UTF8MB4/InnoDB DDL (Phases 1–5)
├── docs/FOODVERSE_API.postman_collection.json
├── static/                      # Mobile-first CSS, XSS-safe JS, generated SVG dish artwork
└── templates/                   # Responsive Bootstrap 5 templates + 403/404/500 error pages
```

---

## Quick Start (Local Development)

1. **Create & activate virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. **Environment configuration:**
   - `.env` is currently pre-configured with `DB_ENGINE=sqlite` for instant local preview.
   - To connect to **MySQL 8.0** (recommended for production):
     ```sql
     CREATE DATABASE foodverse_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
     ```
     Update `.env` (see [.env.example](.env.example)):
     ```env
     DB_ENGINE=mysql
     DB_NAME=foodverse_db
     DB_USER=root
     DB_PASSWORD=your_mysql_password
     DB_HOST=127.0.0.1
     DB_PORT=3306
     ```
     Optionally inspect or provision tables directly using [sql/schema_mysql.sql](sql/schema_mysql.sql).
3. **Migrate & seed all 5 phases:**
   ```powershell
   python manage.py migrate
   python manage.py seed_all
   ```
4. **Run server:**
   ```powershell
   python manage.py runserver
   ```
   Visit **http://127.0.0.1:8000/**

---

## Demo Accounts (Seeded by `seed_all`)

| Role | Email | Password |
|---|---|---|
| **Admin** | `admin@foodverse.local` | `Admin@123` |
| **Restaurant Staff** | `staff@foodverse.local` | `Staff@123` |
| **Customer** | `customer@foodverse.local` | `Customer@123` |

Seeded coupons: `WELCOME10`, `FEAST100`, `BIRYANI50`, `SAVE15`

---

## REST API Reference (`/api/v1/`)

Import **[docs/FOODVERSE_API.postman_collection.json](docs/FOODVERSE_API.postman_collection.json)** into Postman to test every endpoint.

| Prefix | Endpoints |
|---|---|
| `/api/v1/auth/` | `register/`, `login/`, `token/refresh/`, `logout/`, `me/`, `addresses/` |
| `/api/v1/core/` | `restaurant/`, `faqs/`, `notifications/`, `notifications/read-all/`, `tickets/` |
| `/api/v1/menu/` | `categories/`, `items/`, `items/<slug>/`, `reviews/` |
| `/api/v1/orders/` | `cart/`, `cart/items/`, `cart/items/<id>/`, `checkout/`, `""`, `<order_number>/`, `.../pay/verify/`, `.../cancel/`, `.../reorder/` |
| `/api/v1/discovery/` | `food-dna/<slug>/`, `mystery-meal/pick/`, `mystery-meal/history/`, `food-rescue/`, `food-rescue/<id>/claim/`, `time2eat/slots/` |
| `/api/v1/experience/` | `taste-profile/`, `favorites/<id>/toggle/`, `recommendations/`, `build-my-meal/<slug>/`, `foodbot/chat/` |
| `/api/v1/dining/` | `tables/scan/<qr_token>/`, `tablebook/availability/`, `tablebook/reservations/`, `celebration-box/packages/`, `celebration-box/bookings/` |
| `/api/v1/loyalty/` | `rewards/`, `coupons/`, `coupons/validate/`, `mealpass/plans/`, `mealpass/subscriptions/`, `mealpass/subscriptions/<id>/toggle/` |
| `/api/v1/staff/` | `orders/`, `orders/<order_number>/status/`, `menu/<id>/availability/` |

---

## Security & Quality Highlights
- All prices, taxes, delivery fees, BuildMyMeal add-ons, FoodRescue stock counts, coupons, RewardLoop point redemptions, and payment HMAC signatures are validated strictly on the backend inside database transactions (`select_for_update()`).
- Public registration enforces `role=CUSTOMER`; staff routes & APIs require `IsRestaurantStaff`.
- XSS-safe DOM rendering in FoodBot chat and toast notifications.
- DRF rate throttling (`anon: 120/min`, `user: 300/min`), `HttpOnly`/`SameSite` cookies, `X-Frame-Options: DENY`, `CSRF_TRUSTED_ORIGINS`, and automatic HTTPS/HSTS hardening when `DJANGO_DEBUG=False`.
- Automated test suites across all phases (`python manage.py test`).
