-- =============================================================================
-- FOODVERSE - MySQL 8.0 Normalized Database Schema (UTF8MB4 / InnoDB)
-- Single-Restaurant Smart Food Ordering Platform
--
-- Note: Django migrations (`python manage.py migrate`) automatically create
-- and evolve these tables. This SQL file documents the exact relational schema
-- for direct inspection, ER diagramming, and DBA provisioning.
-- =============================================================================

CREATE DATABASE IF NOT EXISTS `foodverse_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `foodverse_db`;

-- =============================================================================
-- PHASE 1: CORE, ACCOUNTS, MENU, ORDERS & PAYMENTS
-- =============================================================================

CREATE TABLE IF NOT EXISTS `core_restaurant_settings` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(120) NOT NULL DEFAULT 'FOODVERSE',
    `tagline` VARCHAR(200) NOT NULL,
    `description` LONGTEXT NOT NULL,
    `phone` VARCHAR(20) NOT NULL,
    `email` VARCHAR(254) NOT NULL,
    `address_line` VARCHAR(255) NOT NULL,
    `city` VARCHAR(80) NOT NULL,
    `state` VARCHAR(80) NOT NULL,
    `pincode` VARCHAR(12) NOT NULL,
    `latitude` DECIMAL(9,6) NULL,
    `longitude` DECIMAL(9,6) NULL,
    `delivery_radius_km` DECIMAL(5,2) NOT NULL DEFAULT 10.00,
    `delivery_fee` DECIMAL(8,2) NOT NULL DEFAULT 40.00,
    `free_delivery_above` DECIMAL(10,2) NOT NULL DEFAULT 499.00,
    `tax_rate_percent` DECIMAL(5,2) NOT NULL DEFAULT 5.00,
    `min_order_amount` DECIMAL(8,2) NOT NULL DEFAULT 99.00,
    `opening_time` TIME NOT NULL,
    `closing_time` TIME NOT NULL,
    `is_open` TINYINT(1) NOT NULL DEFAULT 1,
    `is_accepting_orders` TINYINT(1) NOT NULL DEFAULT 1,
    `estimated_prep_minutes` INT UNSIGNED NOT NULL DEFAULT 25,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `accounts_users` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `password` VARCHAR(128) NOT NULL,
    `last_login` DATETIME(6) NULL,
    `is_superuser` TINYINT(1) NOT NULL DEFAULT 0,
    `username` VARCHAR(150) NOT NULL UNIQUE,
    `first_name` VARCHAR(150) NOT NULL,
    `last_name` VARCHAR(150) NOT NULL,
    `is_staff` TINYINT(1) NOT NULL DEFAULT 0,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `date_joined` DATETIME(6) NOT NULL,
    `email` VARCHAR(254) NOT NULL UNIQUE,
    `phone` VARCHAR(20) NOT NULL DEFAULT '',
    `role` VARCHAR(20) NOT NULL DEFAULT 'CUSTOMER',
    `avatar` VARCHAR(100) NULL,
    `date_of_birth` DATE NULL,
    `email_verified` TINYINT(1) NOT NULL DEFAULT 0,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    INDEX `idx_users_role` (`role`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `accounts_addresses` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `user_id` BIGINT NOT NULL,
    `label` VARCHAR(15) NOT NULL DEFAULT 'HOME',
    `recipient_name` VARCHAR(120) NOT NULL,
    `phone` VARCHAR(20) NOT NULL,
    `address_line1` VARCHAR(255) NOT NULL,
    `address_line2` VARCHAR(255) NOT NULL DEFAULT '',
    `landmark` VARCHAR(150) NOT NULL DEFAULT '',
    `city` VARCHAR(80) NOT NULL,
    `state` VARCHAR(80) NOT NULL,
    `pincode` VARCHAR(12) NOT NULL,
    `latitude` DECIMAL(9,6) NULL,
    `longitude` DECIMAL(9,6) NULL,
    `is_default` TINYINT(1) NOT NULL DEFAULT 0,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_addr_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    INDEX `idx_addr_user_default` (`user_id`, `is_default`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `menu_categories` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(80) NOT NULL UNIQUE,
    `slug` VARCHAR(95) NOT NULL UNIQUE,
    `description` VARCHAR(255) NOT NULL DEFAULT '',
    `icon_class` VARCHAR(60) NOT NULL DEFAULT 'bi-grid',
    `image` VARCHAR(100) NULL,
    `display_order` INT UNSIGNED NOT NULL DEFAULT 0,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    INDEX `idx_cat_active` (`is_active`, `display_order`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `menu_items` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `category_id` BIGINT NOT NULL,
    `name` VARCHAR(140) NOT NULL,
    `slug` VARCHAR(160) NOT NULL UNIQUE,
    `short_description` VARCHAR(220) NOT NULL DEFAULT '',
    `description` LONGTEXT NOT NULL,
    `price` DECIMAL(10,2) NOT NULL,
    `compare_at_price` DECIMAL(10,2) NULL,
    `dietary_type` VARCHAR(15) NOT NULL DEFAULT 'VEG',
    `spice_level` VARCHAR(15) NOT NULL DEFAULT 'MEDIUM',
    `prep_time_minutes` INT UNSIGNED NOT NULL DEFAULT 20,
    `serving_size` VARCHAR(60) NOT NULL DEFAULT '1 plate (Serves 1)',
    `image` VARCHAR(100) NULL,
    `image_url` VARCHAR(255) NOT NULL DEFAULT '',
    `is_available` TINYINT(1) NOT NULL DEFAULT 1,
    `is_featured` TINYINT(1) NOT NULL DEFAULT 0,
    `is_bestseller` TINYINT(1) NOT NULL DEFAULT 0,
    `display_order` INT UNSIGNED NOT NULL DEFAULT 0,
    `rating_avg` DECIMAL(3,2) NOT NULL DEFAULT 0.00,
    `rating_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_item_category` FOREIGN KEY (`category_id`) REFERENCES `menu_categories`(`id`) ON DELETE RESTRICT,
    CONSTRAINT `chk_menuitem_price_nonneg` CHECK (`price` >= 0),
    INDEX `idx_item_cat_avail` (`category_id`, `is_available`),
    INDEX `idx_item_filter` (`dietary_type`, `spice_level`, `price`),
    INDEX `idx_item_featured` (`is_featured`, `is_available`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `orders_carts` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `user_id` BIGINT NOT NULL UNIQUE,
    `notes` VARCHAR(255) NOT NULL DEFAULT '',
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_cart_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `orders_cart_items` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `cart_id` BIGINT NOT NULL,
    `menu_item_id` BIGINT NOT NULL,
    `quantity` INT UNSIGNED NOT NULL DEFAULT 1,
    `special_instructions` VARCHAR(200) NOT NULL DEFAULT '',
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_cartitem_cart` FOREIGN KEY (`cart_id`) REFERENCES `orders_carts`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_cartitem_item` FOREIGN KEY (`menu_item_id`) REFERENCES `menu_items`(`id`) ON DELETE CASCADE,
    CONSTRAINT `uniq_cart_menuitem` UNIQUE (`cart_id`, `menu_item_id`),
    CONSTRAINT `chk_cartitem_qty_pos` CHECK (`quantity` >= 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `orders_orders` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `order_number` VARCHAR(28) NOT NULL UNIQUE,
    `user_id` BIGINT NOT NULL,
    `order_type` VARCHAR(15) NOT NULL DEFAULT 'DELIVERY',
    `status` VARCHAR(20) NOT NULL DEFAULT 'PLACED',
    `payment_method` VARCHAR(15) NOT NULL DEFAULT 'COD',
    `payment_status` VARCHAR(15) NOT NULL DEFAULT 'PENDING',
    `delivery_address_id` BIGINT NULL,
    `delivery_address_snapshot` LONGTEXT NOT NULL,
    `contact_name` VARCHAR(120) NOT NULL DEFAULT '',
    `contact_phone` VARCHAR(20) NOT NULL DEFAULT '',
    `subtotal` DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    `discount_amount` DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    `tax_amount` DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    `delivery_fee` DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    `total_amount` DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    `customer_notes` LONGTEXT NOT NULL,
    `kitchen_notes` LONGTEXT NOT NULL,
    `rejection_reason` VARCHAR(255) NOT NULL DEFAULT '',
    `estimated_ready_at` DATETIME(6) NULL,
    `confirmed_at` DATETIME(6) NULL,
    `preparing_at` DATETIME(6) NULL,
    `ready_at` DATETIME(6) NULL,
    `out_for_delivery_at` DATETIME(6) NULL,
    `completed_at` DATETIME(6) NULL,
    `cancelled_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_order_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_order_addr` FOREIGN KEY (`delivery_address_id`) REFERENCES `accounts_addresses`(`id`) ON DELETE SET NULL,
    CONSTRAINT `chk_order_total_nonneg` CHECK (`total_amount` >= 0),
    INDEX `idx_order_user_dt` (`user_id`, `created_at`),
    INDEX `idx_order_status_dt` (`status`, `created_at`),
    INDEX `idx_order_payment` (`payment_status`, `payment_method`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `orders_order_items` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `order_id` BIGINT NOT NULL,
    `menu_item_id` BIGINT NULL,
    `item_name_snapshot` VARCHAR(140) NOT NULL,
    `unit_price_snapshot` DECIMAL(10,2) NOT NULL,
    `dietary_type_snapshot` VARCHAR(15) NOT NULL DEFAULT 'VEG',
    `quantity` INT UNSIGNED NOT NULL,
    `line_total` DECIMAL(10,2) NOT NULL,
    `special_instructions` VARCHAR(200) NOT NULL DEFAULT '',
    CONSTRAINT `fk_orderitem_order` FOREIGN KEY (`order_id`) REFERENCES `orders_orders`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_orderitem_item` FOREIGN KEY (`menu_item_id`) REFERENCES `menu_items`(`id`) ON DELETE SET NULL,
    CONSTRAINT `chk_orderitem_qty_pos` CHECK (`quantity` >= 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `orders_status_history` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `order_id` BIGINT NOT NULL,
    `from_status` VARCHAR(20) NOT NULL DEFAULT '',
    `to_status` VARCHAR(20) NOT NULL,
    `changed_by_id` BIGINT NULL,
    `note` VARCHAR(255) NOT NULL DEFAULT '',
    `created_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_hist_order` FOREIGN KEY (`order_id`) REFERENCES `orders_orders`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_hist_user` FOREIGN KEY (`changed_by_id`) REFERENCES `accounts_users`(`id`) ON DELETE SET NULL,
    INDEX `idx_history_order_dt` (`order_id`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `orders_payments` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `order_id` BIGINT NOT NULL,
    `transaction_id` VARCHAR(64) NOT NULL UNIQUE,
    `gateway` VARCHAR(20) NOT NULL DEFAULT 'MOCK',
    `gateway_order_id` VARCHAR(120) NOT NULL DEFAULT '',
    `gateway_payment_id` VARCHAR(120) NOT NULL DEFAULT '',
    `gateway_signature` VARCHAR(255) NOT NULL DEFAULT '',
    `amount` DECIMAL(10,2) NOT NULL,
    `currency` VARCHAR(8) NOT NULL DEFAULT 'INR',
    `status` VARCHAR(15) NOT NULL DEFAULT 'INITIATED',
    `raw_response` JSON NOT NULL,
    `verified_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_payment_order` FOREIGN KEY (`order_id`) REFERENCES `orders_orders`(`id`) ON DELETE CASCADE,
    INDEX `idx_payment_order_status` (`order_id`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `menu_reviews` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `user_id` BIGINT NOT NULL,
    `menu_item_id` BIGINT NOT NULL,
    `order_id` BIGINT NULL,
    `rating` SMALLINT UNSIGNED NOT NULL,
    `title` VARCHAR(120) NOT NULL DEFAULT '',
    `comment` LONGTEXT NOT NULL,
    `is_verified_purchase` TINYINT(1) NOT NULL DEFAULT 0,
    `is_visible` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_review_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_review_item` FOREIGN KEY (`menu_item_id`) REFERENCES `menu_items`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_review_order` FOREIGN KEY (`order_id`) REFERENCES `orders_orders`(`id`) ON DELETE SET NULL,
    CONSTRAINT `uniq_review_user_item` UNIQUE (`user_id`, `menu_item_id`),
    CONSTRAINT `chk_review_rating_1_5` CHECK (`rating` BETWEEN 1 AND 5),
    INDEX `idx_review_item_vis` (`menu_item_id`, `is_visible`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `core_notifications` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `user_id` BIGINT NOT NULL,
    `notif_type` VARCHAR(20) NOT NULL DEFAULT 'ORDER',
    `title` VARCHAR(140) NOT NULL,
    `message` LONGTEXT NOT NULL,
    `link_url` VARCHAR(255) NOT NULL DEFAULT '',
    `is_read` TINYINT(1) NOT NULL DEFAULT 0,
    `read_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_notif_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    INDEX `idx_notif_user_read_dt` (`user_id`, `is_read`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `core_faq_items` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `category` VARCHAR(20) NOT NULL DEFAULT 'ORDERING',
    `question` VARCHAR(255) NOT NULL,
    `answer` LONGTEXT NOT NULL,
    `display_order` INT UNSIGNED NOT NULL DEFAULT 0,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `core_support_tickets` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `ticket_number` VARCHAR(24) NOT NULL UNIQUE,
    `user_id` BIGINT NOT NULL,
    `order_id` BIGINT NULL,
    `category` VARCHAR(20) NOT NULL DEFAULT 'ORDER_ISSUE',
    `subject` VARCHAR(160) NOT NULL,
    `message` LONGTEXT NOT NULL,
    `status` VARCHAR(20) NOT NULL DEFAULT 'OPEN',
    `staff_response` LONGTEXT NOT NULL,
    `resolved_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_ticket_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_ticket_order` FOREIGN KEY (`order_id`) REFERENCES `orders_orders`(`id`) ON DELETE SET NULL,
    INDEX `idx_ticket_status_dt` (`status`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- PHASE 2: FOODDNA, MYSTERYMEAL, FOODRESCUE & TIME2EAT
-- =============================================================================

CREATE TABLE IF NOT EXISTS `menu_food_dna` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `menu_item_id` BIGINT NOT NULL UNIQUE,
    `ingredients` LONGTEXT NOT NULL,
    `allergens` VARCHAR(255) NOT NULL DEFAULT '',
    `dietary_tags` VARCHAR(255) NOT NULL DEFAULT '',
    `portion_weight_grams` INT UNSIGNED NOT NULL DEFAULT 300,
    `calories_kcal` INT UNSIGNED NOT NULL DEFAULT 0,
    `protein_g` DECIMAL(6,1) NOT NULL DEFAULT 0.0,
    `carbs_g` DECIMAL(6,1) NOT NULL DEFAULT 0.0,
    `fat_g` DECIMAL(6,1) NOT NULL DEFAULT 0.0,
    `fiber_g` DECIMAL(6,1) NOT NULL DEFAULT 0.0,
    `sugar_g` DECIMAL(6,1) NOT NULL DEFAULT 0.0,
    `sodium_mg` INT UNSIGNED NOT NULL DEFAULT 0,
    `cooking_method` VARCHAR(120) NOT NULL DEFAULT 'Freshly cooked to order',
    `preparation_notes` LONGTEXT NOT NULL,
    `oil_type` VARCHAR(80) NOT NULL DEFAULT 'Cold-pressed / Pure Ghee',
    `shelf_life_hours` SMALLINT UNSIGNED NOT NULL DEFAULT 4,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_fooddna_item` FOREIGN KEY (`menu_item_id`) REFERENCES `menu_items`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `discovery_mystery_logs` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `user_id` BIGINT NULL,
    `menu_item_id` BIGINT NOT NULL,
    `max_budget` DECIMAL(10,2) NOT NULL,
    `dietary_filter` VARCHAR(15) NOT NULL DEFAULT '',
    `spice_filter` VARCHAR(15) NOT NULL DEFAULT '',
    `category_filter` VARCHAR(80) NOT NULL DEFAULT '',
    `added_to_cart` TINYINT(1) NOT NULL DEFAULT 0,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_mystery_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_mystery_item` FOREIGN KEY (`menu_item_id`) REFERENCES `menu_items`(`id`) ON DELETE CASCADE,
    INDEX `idx_mystery_user_dt` (`user_id`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `discovery_food_rescue` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `menu_item_id` BIGINT NOT NULL,
    `original_price` DECIMAL(10,2) NOT NULL,
    `rescue_price` DECIMAL(10,2) NOT NULL,
    `initial_quantity` INT UNSIGNED NOT NULL,
    `quantity_available` INT UNSIGNED NOT NULL DEFAULT 1,
    `prepared_at` DATETIME(6) NOT NULL,
    `collection_deadline` DATETIME(6) NOT NULL,
    `safety_note` VARCHAR(255) NOT NULL,
    `status` VARCHAR(15) NOT NULL DEFAULT 'ACTIVE',
    `created_by_id` BIGINT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_rescue_item` FOREIGN KEY (`menu_item_id`) REFERENCES `menu_items`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_rescue_user` FOREIGN KEY (`created_by_id`) REFERENCES `accounts_users`(`id`) ON DELETE SET NULL,
    CONSTRAINT `chk_rescue_qty_nonneg` CHECK (`quantity_available` >= 0),
    CONSTRAINT `chk_rescue_price_pos` CHECK (`rescue_price` > 0),
    INDEX `idx_rescue_status_dl` (`status`, `collection_deadline`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `discovery_time_slots` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `label` VARCHAR(60) NOT NULL,
    `start_time` TIME NOT NULL,
    `end_time` TIME NOT NULL,
    `slot_type` VARCHAR(15) NOT NULL DEFAULT 'BOTH',
    `max_orders` INT UNSIGNED NOT NULL DEFAULT 15,
    `lead_time_minutes` INT UNSIGNED NOT NULL DEFAULT 45,
    `display_order` INT UNSIGNED NOT NULL DEFAULT 0,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Phase 2 Order/Cart extensions:
-- ALTER TABLE `orders_cart_items` ADD COLUMN `rescue_listing_id` BIGINT NULL,
--   ADD CONSTRAINT `fk_cartitem_rescue` FOREIGN KEY (`rescue_listing_id`) REFERENCES `discovery_food_rescue`(`id`) ON DELETE SET NULL;
-- ALTER TABLE `orders_orders` ADD COLUMN `is_scheduled` TINYINT(1) NOT NULL DEFAULT 0,
--   ADD COLUMN `scheduled_for` DATETIME(6) NULL,
--   ADD COLUMN `time_slot_id` BIGINT NULL,
--   ADD COLUMN `time_slot_label_snapshot` VARCHAR(80) NOT NULL DEFAULT '',
--   ADD CONSTRAINT `fk_order_timeslot` FOREIGN KEY (`time_slot_id`) REFERENCES `discovery_time_slots`(`id`) ON DELETE SET NULL;
-- ALTER TABLE `orders_order_items` ADD COLUMN `is_food_rescue` TINYINT(1) NOT NULL DEFAULT 0,
--   ADD COLUMN `rescue_listing_id` BIGINT NULL,
--   ADD CONSTRAINT `fk_orderitem_rescue` FOREIGN KEY (`rescue_listing_id`) REFERENCES `discovery_food_rescue`(`id`) ON DELETE SET NULL;

-- =============================================================================
-- PHASE 3: TASTEPROFILE, BUILDMYMEAL & FOODBOT
-- =============================================================================

CREATE TABLE IF NOT EXISTS `experience_taste_profiles` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `user_id` BIGINT NOT NULL UNIQUE,
    `dietary_preference` VARCHAR(15) NOT NULL DEFAULT 'ANY',
    `spice_preference` VARCHAR(15) NOT NULL DEFAULT 'MEDIUM',
    `preferred_max_budget` DECIMAL(10,2) NULL,
    `avoid_allergens` VARCHAR(255) NOT NULL DEFAULT '',
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_taste_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `experience_customization_groups` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(100) NOT NULL,
    `description` VARCHAR(200) NOT NULL DEFAULT '',
    `selection_type` VARCHAR(10) NOT NULL DEFAULT 'MULTI',
    `is_required` TINYINT(1) NOT NULL DEFAULT 0,
    `max_selections` SMALLINT UNSIGNED NOT NULL DEFAULT 4,
    `display_order` INT UNSIGNED NOT NULL DEFAULT 0,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `experience_customization_options` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `group_id` BIGINT NOT NULL,
    `name` VARCHAR(100) NOT NULL,
    `extra_price` DECIMAL(8,2) NOT NULL DEFAULT 0.00,
    `is_default` TINYINT(1) NOT NULL DEFAULT 0,
    `is_available` TINYINT(1) NOT NULL DEFAULT 1,
    `display_order` INT UNSIGNED NOT NULL DEFAULT 0,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_custopt_group` FOREIGN KEY (`group_id`) REFERENCES `experience_customization_groups`(`id`) ON DELETE CASCADE,
    CONSTRAINT `chk_custopt_price_nonneg` CHECK (`extra_price` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `experience_chat_sessions` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `user_id` BIGINT NULL,
    `session_key` VARCHAR(64) NOT NULL DEFAULT '',
    `title` VARCHAR(120) NOT NULL DEFAULT 'FoodBot Chat',
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_chatsess_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    INDEX `idx_chatsess_key` (`session_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `experience_chat_messages` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `session_id` BIGINT NOT NULL,
    `sender` VARCHAR(10) NOT NULL,
    `message` LONGTEXT NOT NULL,
    `recommended_items` JSON NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_chatmsg_sess` FOREIGN KEY (`session_id`) REFERENCES `experience_chat_sessions`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- PHASE 4: SCAN2DINE, TABLEBOOK & CELEBRATIONBOX
-- =============================================================================

CREATE TABLE IF NOT EXISTS `dining_tables` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `table_number` VARCHAR(12) NOT NULL UNIQUE,
    `label` VARCHAR(60) NOT NULL,
    `zone` VARCHAR(15) NOT NULL DEFAULT 'INDOOR',
    `capacity` SMALLINT UNSIGNED NOT NULL DEFAULT 4,
    `qr_token` VARCHAR(48) NOT NULL UNIQUE,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `dining_table_reservations` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `booking_code` VARCHAR(24) NOT NULL UNIQUE,
    `user_id` BIGINT NOT NULL,
    `table_id` BIGINT NOT NULL,
    `reservation_date` DATE NOT NULL,
    `time_slot` VARCHAR(20) NOT NULL,
    `guest_count` SMALLINT UNSIGNED NOT NULL,
    `contact_name` VARCHAR(120) NOT NULL,
    `contact_phone` VARCHAR(20) NOT NULL,
    `special_request` VARCHAR(255) NOT NULL DEFAULT '',
    `status` VARCHAR(15) NOT NULL DEFAULT 'CONFIRMED',
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_res_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_res_table` FOREIGN KEY (`table_id`) REFERENCES `dining_tables`(`id`) ON DELETE RESTRICT,
    INDEX `idx_res_date_slot_st` (`reservation_date`, `time_slot`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `dining_celebration_packages` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(120) NOT NULL,
    `slug` VARCHAR(140) NOT NULL UNIQUE,
    `occasion_type` VARCHAR(20) NOT NULL DEFAULT 'BIRTHDAY',
    `description` LONGTEXT NOT NULL,
    `base_price` DECIMAL(10,2) NOT NULL,
    `max_guests` SMALLINT UNSIGNED NOT NULL DEFAULT 6,
    `decorations_included` LONGTEXT NOT NULL,
    `cake_included` VARCHAR(140) NOT NULL,
    `meal_arrangement` LONGTEXT NOT NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `display_order` INT UNSIGNED NOT NULL DEFAULT 0,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `dining_celebration_bookings` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `booking_code` VARCHAR(24) NOT NULL UNIQUE,
    `user_id` BIGINT NOT NULL,
    `package_id` BIGINT NOT NULL,
    `event_date` DATE NOT NULL,
    `event_time` VARCHAR(20) NOT NULL DEFAULT '7:00 PM',
    `guest_count` SMALLINT UNSIGNED NOT NULL,
    `honoree_name` VARCHAR(120) NOT NULL DEFAULT '',
    `cake_message` VARCHAR(140) NOT NULL DEFAULT '',
    `decoration_notes` LONGTEXT NOT NULL,
    `contact_name` VARCHAR(120) NOT NULL,
    `contact_phone` VARCHAR(20) NOT NULL,
    `package_price_snapshot` DECIMAL(10,2) NOT NULL,
    `status` VARCHAR(15) NOT NULL DEFAULT 'CONFIRMED',
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_cb_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_cb_pkg` FOREIGN KEY (`package_id`) REFERENCES `dining_celebration_packages`(`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =============================================================================
-- PHASE 5: REWARDLOOP & MEALPASS (ALL 12 SMART MODULES COMPLETE)
-- =============================================================================

CREATE TABLE IF NOT EXISTS `loyalty_accounts` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `user_id` BIGINT NOT NULL UNIQUE,
    `points_balance` INT UNSIGNED NOT NULL DEFAULT 0,
    `lifetime_points` INT UNSIGNED NOT NULL DEFAULT 0,
    `tier` VARCHAR(12) NOT NULL DEFAULT 'BRONZE',
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_loyalty_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    CONSTRAINT `chk_loyalty_bal_nonneg` CHECK (`points_balance` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `loyalty_point_transactions` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `account_id` BIGINT NOT NULL,
    `tx_type` VARCHAR(10) NOT NULL,
    `points` INT NOT NULL,
    `balance_after` INT UNSIGNED NOT NULL,
    `order_id` BIGINT NULL,
    `description` VARCHAR(255) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_pttx_acc` FOREIGN KEY (`account_id`) REFERENCES `loyalty_accounts`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_pttx_order` FOREIGN KEY (`order_id`) REFERENCES `orders_orders`(`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `loyalty_coupons` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `code` VARCHAR(32) NOT NULL UNIQUE,
    `title` VARCHAR(120) NOT NULL,
    `description` VARCHAR(255) NOT NULL DEFAULT '',
    `discount_type` VARCHAR(10) NOT NULL DEFAULT 'PERCENT',
    `discount_value` DECIMAL(8,2) NOT NULL,
    `max_discount_amount` DECIMAL(8,2) NULL,
    `min_order_amount` DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    `valid_from` DATETIME(6) NOT NULL,
    `valid_until` DATETIME(6) NOT NULL,
    `usage_limit` INT UNSIGNED NOT NULL DEFAULT 500,
    `used_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `per_user_limit` INT UNSIGNED NOT NULL DEFAULT 3,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `loyalty_coupon_usages` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `coupon_id` BIGINT NOT NULL,
    `user_id` BIGINT NOT NULL,
    `order_id` BIGINT NOT NULL,
    `discount_applied` DECIMAL(10,2) NOT NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_cu_coupon` FOREIGN KEY (`coupon_id`) REFERENCES `loyalty_coupons`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_cu_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_cu_order` FOREIGN KEY (`order_id`) REFERENCES `orders_orders`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `loyalty_meal_plans` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(120) NOT NULL,
    `slug` VARCHAR(140) NOT NULL UNIQUE,
    `duration_type` VARCHAR(12) NOT NULL DEFAULT 'WEEKLY',
    `duration_days` SMALLINT UNSIGNED NOT NULL DEFAULT 7,
    `meals_per_day` SMALLINT UNSIGNED NOT NULL DEFAULT 1,
    `total_meals` SMALLINT UNSIGNED NOT NULL DEFAULT 7,
    `price` DECIMAL(10,2) NOT NULL,
    `dietary_type` VARCHAR(10) NOT NULL DEFAULT 'VEG',
    `description` LONGTEXT NOT NULL,
    `sample_menu_summary` LONGTEXT NOT NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `display_order` INT UNSIGNED NOT NULL DEFAULT 0,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `loyalty_user_subscriptions` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `subscription_code` VARCHAR(24) NOT NULL UNIQUE,
    `user_id` BIGINT NOT NULL,
    `plan_id` BIGINT NOT NULL,
    `start_date` DATE NOT NULL,
    `end_date` DATE NOT NULL,
    `preferred_slot` VARCHAR(20) NOT NULL DEFAULT 'LUNCH',
    `delivery_address_id` BIGINT NULL,
    `delivery_notes` VARCHAR(255) NOT NULL DEFAULT '',
    `status` VARCHAR(12) NOT NULL DEFAULT 'ACTIVE',
    `meals_delivered` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    `meals_remaining` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    `total_paid_snapshot` DECIMAL(10,2) NOT NULL,
    `paused_at` DATETIME(6) NULL,
    `created_at` DATETIME(6) NOT NULL,
    `updated_at` DATETIME(6) NOT NULL,
    CONSTRAINT `fk_sub_user` FOREIGN KEY (`user_id`) REFERENCES `accounts_users`(`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_sub_plan` FOREIGN KEY (`plan_id`) REFERENCES `loyalty_meal_plans`(`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_sub_addr` FOREIGN KEY (`delivery_address_id`) REFERENCES `accounts_addresses`(`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `loyalty_meal_schedule` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `subscription_id` BIGINT NOT NULL,
    `scheduled_date` DATE NOT NULL,
    `meal_slot` VARCHAR(12) NOT NULL DEFAULT 'LUNCH',
    `dish_summary` VARCHAR(180) NOT NULL,
    `status` VARCHAR(12) NOT NULL DEFAULT 'SCHEDULED',
    CONSTRAINT `fk_sched_sub` FOREIGN KEY (`subscription_id`) REFERENCES `loyalty_user_subscriptions`(`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
