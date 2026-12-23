BEGIN;

-- Additive migration. Run once, after 001_initial_schema.sql.
ALTER TABLE twiggy.users
    ADD COLUMN delivery_lat double precision,
    ADD COLUMN delivery_lng double precision,
    ADD COLUMN profile_version bigint NOT NULL DEFAULT 0,
    ADD CONSTRAINT delivery_coordinates_valid CHECK (
        (delivery_lat IS NULL AND delivery_lng IS NULL) OR
        (delivery_lat IS NOT NULL AND delivery_lng IS NOT NULL
         AND delivery_lat BETWEEN -90 AND 90 AND delivery_lng BETWEEN -180 AND 180)
    );

CREATE FUNCTION twiggy.bump_profile_version() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF ROW(NEW.city,NEW.address,NEW.diet,NEW.allergens,NEW.budget,NEW.delivery_lat,NEW.delivery_lng)
       IS DISTINCT FROM
       ROW(OLD.city,OLD.address,OLD.diet,OLD.allergens,OLD.budget,OLD.delivery_lat,OLD.delivery_lng) THEN
        NEW.profile_version := OLD.profile_version + 1;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER user_profile_version
BEFORE UPDATE ON twiggy.users FOR EACH ROW EXECUTE FUNCTION twiggy.bump_profile_version();

CREATE TABLE twiggy.carts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL UNIQUE REFERENCES twiggy.users(id) ON DELETE CASCADE,
    revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
    budget_limit numeric(12,2) CHECK (budget_limit > 0),
    UNIQUE (id,user_id)
);

CREATE TABLE twiggy.cart_items (
    cart_id uuid NOT NULL REFERENCES twiggy.carts(id) ON DELETE CASCADE,
    dish_id text NOT NULL REFERENCES twiggy.dishes(id) ON DELETE RESTRICT,
    quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 99),
    PRIMARY KEY (cart_id,dish_id)
);

CREATE TABLE twiggy.order_confirmations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES twiggy.users(id) ON DELETE CASCADE,
    cart_id uuid NOT NULL,
    cart_revision bigint NOT NULL,
    profile_version bigint NOT NULL,
    snapshot jsonb NOT NULL,
    total numeric(14,2) NOT NULL CHECK (total > 0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL,
    high_value_confirmed_at timestamptz,
    used_at timestamptz,
    UNIQUE(id,user_id),
    FOREIGN KEY (cart_id,user_id) REFERENCES twiggy.carts(id,user_id) ON DELETE CASCADE,
    CHECK (expires_at > created_at)
);
CREATE INDEX confirmations_user_expiry ON twiggy.order_confirmations(user_id,expires_at);

CREATE TABLE twiggy.orders (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES twiggy.users(id) ON DELETE CASCADE,
    confirmation_id uuid NOT NULL UNIQUE,
    status text NOT NULL DEFAULT 'PLACED'
        CHECK (status IN ('PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED','CANCELLED')),
    total numeric(14,2) NOT NULL CHECK (total > 0),
    eta_minutes integer NOT NULL CHECK (eta_minutes > 0),
    placed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    cancelled_at timestamptz,
    delivery_snapshot jsonb NOT NULL,
    CHECK ((status = 'CANCELLED') = (cancelled_at IS NOT NULL)),
    FOREIGN KEY (confirmation_id,user_id) REFERENCES twiggy.order_confirmations(id,user_id)
      DEFERRABLE INITIALLY DEFERRED
);
CREATE INDEX orders_user_placed ON twiggy.orders(user_id,placed_at DESC);

CREATE TABLE twiggy.order_items (
    order_id uuid NOT NULL REFERENCES twiggy.orders(id) ON DELETE CASCADE,
    dish_id text NOT NULL REFERENCES twiggy.dishes(id) ON DELETE RESTRICT,
    restaurant_id text NOT NULL REFERENCES twiggy.restaurants(id) ON DELETE RESTRICT,
    dish_name text NOT NULL,
    restaurant_name text NOT NULL,
    quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 99),
    unit_price numeric(10,2) NOT NULL CHECK (unit_price > 0),
    PRIMARY KEY(order_id,dish_id)
);

REVOKE ALL ON twiggy.carts,twiggy.cart_items,twiggy.order_confirmations,
              twiggy.orders,twiggy.order_items FROM PUBLIC,anon,authenticated;
COMMIT;
