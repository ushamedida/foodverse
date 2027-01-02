# FOODVERSE Frontend Overview

This document lists all frontend templates, static assets, media dish photos, and how each frontend view connects to Django routes and `/api/v1/` endpoints.

---

## 1. Tech Stack
- **Markup & Templating:** HTML5 + Django Template Language (DTL)
- **Styling:** Bootstrap 5.3.3 + Bootstrap Icons 1.11.3 + Google Fonts (`DM Serif Display`, `Plus Jakarta Sans`) + custom mobile-first theme in `static/css/foodverse.css`
- **Client-Side Scripting:** Vanilla ES6+ JavaScript in `static/js/foodverse.js` plus inline feature scripts (FoodBot, BuildMyMeal dynamic preview, Time2Eat slot loader, RewardLoop coupon verification, FoodRescue countdowns, Scan2Dine QR generator, and live Order Tracking polling)

---

## 2. Static & Media Assets

### CSS & JavaScript
| File | Purpose |
|---|---|
| `static/css/foodverse.css` | Design tokens (`--fv-primary`, `--fv-dark`, `--fv-bg`), sticky navbar, hero cards, dish cards, veg/non-veg/egg indicators, 6-stage order stepper, staff order tickets, and mobile bottom app bar |
| `static/js/foodverse.js` | `window.FOODVERSE.csrfToken()`, XSS-safe `toast()`, `updateCartBadges()`, and global `form[data-ajax-cart]` fetch interceptor |

### Dish Artwork (`static/img/dishes/` & `media/dishes/`)
- **Fallback & Category SVGs (`static/img/dishes/`):** `default-dish.svg`, `starters.svg`, `biryani.svg`, `curries.svg`, `breads.svg`, `south-indian.svg`, `desserts-drinks.svg`
- **Local Studio Photos (`media/dishes/`):** `chicken-malai-kebab.jpg`, `crispy-gobi-manchurian.jpg`, `egg-pepper-roast-biryani.jpg`, `garlic-butter-naan.jpg`, `kolhapuri-veg-kadhai.jpg`, `tandoori-whole-wheat-roti.jpg`
- **External Photos:** Verified Unsplash, Pexels, and Wikimedia Commons URLs stored in `MenuItem.image_url` (with automatic `onerror` fallback to `/static/img/dishes/default-dish.svg`)

---

## 3. Templates & Route / API Connections

### Base Layout, Partials & Error Pages
| Template | Role | Connected Context / APIs |
|---|---|---|
| `templates/base.html` | Master shell: top navbar (Home, Menu, Discover, Dine-In, Rewards, My Orders, Help, Staff Console), Scan2Dine banner, kitchen-paused banner, flash alerts, footer, mobile bottom nav bar, toast container | Receives `restaurant`, `cart_count`, `unread_notif_count`, `active_dine_in_table` from `apps.core.context_processors.foodverse_globals` |
| `templates/includes/_dish_card.html` | Reusable dish card (image, bestseller/discount badges, rating pill, veg/egg/non-veg dot, spice chip, price, AJAX Add button) | Posts to `POST /orders/cart/add/` (`orders:cart_add`) via `data-ajax-cart` |
| `templates/includes/_status_badge.html` | Color-coded order status pill (`PLACED` → `COMPLETED`, `CANCELLED`, `REJECTED`) | Used across customer order pages and staff dashboard |
| `templates/includes/_foodbot_widget.html` | Floating slide-up AI chat drawer on customer pages | `POST /api/v1/experience/foodbot/chat/` (`X-CSRFToken`) |
| `templates/403.html`, `404.html`, `500.html` | Branded error pages | Rendered by Django error handlers when `DJANGO_DEBUG=False` |

### Core & Accounts Pages
| Template | Web URL | Backend View | Actions / Connections |
|---|---|---|---|
| `templates/core/home.html` | `/` | `apps.core.views.home_view` | Displays categories, featured/bestseller dishes, 12-module status grid, and guest reviews |
| `templates/core/notifications.html` | `/notifications/` | `apps.core.views.notifications_view` | `POST /notifications/read-all/` marks all notifications read |
| `templates/core/help_support.html` | `/help/` | `apps.core.views.help_support_view` | Accordion FAQs + `POST /help/` creates a `SupportTicket` optionally linked to an order |
| `templates/accounts/login.html` | `/account/login/` | `apps.accounts.views.login_view` | Authenticates by email or username via session auth; redirects staff to `/staff/` |
| `templates/accounts/register.html` | `/account/register/` | `apps.accounts.views.register_view` | Creates a `CUSTOMER` user and signs in |
| `templates/accounts/profile.html` | `/account/profile/` | `apps.accounts.views.profile_view` | Profile/avatar update + saved addresses (`set_default_address`, `delete_address`) |

### Menu, Orders & Payments Pages
| Template | Web URL | Backend View | Actions / API Connections |
|---|---|---|---|
| `templates/menu/menu_list.html` | `/menu/` | `apps.menu.views.menu_list_view` | GET filter form (`q`, `category`, `dietary`, `spice`, `min_price`, `max_price`, `available`, `sort`) + pagination |
| `templates/menu/dish_detail.html` | `/menu/<slug>/` | `apps.menu.views.dish_detail_view` | Shows FoodDNA panel, active FoodRescue banner, TasteProfile heart toggle (`POST /experience/favorites/<id>/toggle/`), BuildMyMeal customizer with live JS price preview (`POST /orders/cart/add/`), and verified Reviews form |
| `templates/orders/cart.html` | `/orders/cart/` | `apps.orders.views.cart_view` | Displays regular & FoodRescue items + BuildMyMeal summaries; `POST /orders/cart/update/<id>/` and `/remove/<id>/`; server-calculated bill summary |
| `templates/orders/checkout.html` | `/orders/checkout/` | `apps.orders.views.checkout_view` | Switches `DELIVERY` / `PICKUP` / `DINE_IN` (Scan2Dine); loads Time2Eat slots via `GET /api/v1/discovery/time2eat/slots/`; verifies coupons via `POST /api/v1/loyalty/coupons/validate/`; submits order to `create_order_from_cart()` |
| `templates/orders/payment_sandbox.html` | `/orders/<order_number>/pay/` | `apps.orders.views.payment_sandbox_view` | Simulates online payment (`success` / `failed`) or switches to COD |
| `templates/orders/order_detail.html` | `/orders/<order_number>/` | `apps.orders.views.order_detail_view` | 6-stage live tracker polling `GET /api/v1/orders/<order_number>/` every 10s; Reorder (`POST .../reorder/`); Cancel (`POST .../cancel/`) |
| `templates/orders/order_history.html` | `/orders/history/` | `apps.orders.views.order_history_view` | Filterable list of past/active orders + one-click Reorder |

### Smart Modules Pages (Phases 2–5)
| Template | Web URL | Backend View | Actions / API Connections |
|---|---|---|---|
| `templates/discovery/mystery_meal.html` | `/discovery/mystery-meal/` | `apps.discovery.views.mystery_meal_view` | Budget/dietary/spice surprise picker + FoodDNA badges + Add to Cart |
| `templates/discovery/food_rescue.html` | `/discovery/food_rescue/` | `apps.discovery.views.food_rescue_view` | Surplus listings with JS live countdown timers + `POST /discovery/food-rescue/<id>/claim/` |
| `templates/discovery/time2eat.html` | `/discovery/time2eat/` | `apps.discovery.views.time2eat_view` | 7-day slot browser storing chosen slot in session for checkout |
| `templates/experience/taste_profile.html` | `/experience/taste-profile/` | `apps.experience.views.taste_profile_view` | Saves dietary, spice, budget, avoided allergens, and categories; lists personalized picks & favorites |
| `templates/experience/foodbot.html` | `/experience/foodbot/` | `apps.experience.views.foodbot_view` | Full-page AI chat UI calling `POST /api/v1/experience/foodbot/chat/` with quick-prompt chips |
| `templates/dining/scan2dine.html` | `/dine/scan2dine/` | `apps.dining.views.scan2dine_hub_view` | Generates QR codes (`qrcodejs`) pointing to `/dine/scan/<qr_token>/` |
| `templates/dining/table_book.html` | `/dine/tablebook/` | `apps.dining.views.table_book_view` | Checks live table availability by date/slot/guests/zone and confirms reservations |
| `templates/dining/celebration_box.html` | `/dine/celebration-box/` | `apps.dining.views.celebration_box_view` | Lists celebration packages and submits advance event bookings |
| `templates/loyalty/rewards.html` | `/loyalty/rewards/` | `apps.loyalty.views.rewards_view` | Shows tier progress, points balance, copyable coupons, and transaction ledger |
| `templates/loyalty/mealpass.html` | `/loyalty/mealpass/` | `apps.loyalty.views.mealpass_view` | Subscribes to weekly/monthly meal plans and toggles `pause`/`resume` via `POST /loyalty/mealpass/<id>/toggle/` |

### Staff Console Pages
| Template | Web URL | Backend View | Actions |
|---|---|---|---|
| `templates/staff/dashboard.html` | `/staff/` | `apps.staff.views.dashboard_view` | Live KPIs, kitchen pause toggle, auto-refreshing order queue, status transitions (`POST /staff/orders/<order_number>/status/`), reject modal |
| `templates/staff/menu_stock.html` | `/staff/menu/` | `apps.staff.views.menu_stock_view` | One-click Available / Sold Out toggle per dish |
| `templates/staff/food_rescue.html` | `/staff/food-rescue/` | `apps.staff.views.food_rescue_manage_view` | Publish surplus batches, adjust stock counts, pause/resume deals |
| `templates/staff/bookings.html` | `/staff/bookings/` | `apps.staff.views.bookings_manage_view` | Manage TableBook & CelebrationBox statuses + test Scan2Dine QR links |
| `templates/staff/tickets.html` | `/staff/tickets/` | `apps.staff.views.tickets_view` | Update support ticket status and send staff replies |
