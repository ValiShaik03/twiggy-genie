BEGIN;

-- Backend-only schema: not exposed through Supabase's browser Data API.
CREATE SCHEMA twiggy;
REVOKE ALL ON SCHEMA twiggy FROM PUBLIC, anon, authenticated;

CREATE TABLE twiggy.users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text NOT NULL UNIQUE CHECK (email = lower(email)),
    password_hash text,
    is_eval_user boolean NOT NULL DEFAULT false,
    city text NOT NULL CHECK (city IN ('Bengaluru','Mumbai','Delhi','Hyderabad','Chennai','Pune')),
    address text NOT NULL DEFAULT '',
    diet text NOT NULL CHECK (diet IN ('veg','jain','eggetarian','nonveg')),
    allergens text[] NOT NULL DEFAULT '{}',
    budget integer NOT NULL CHECK (budget > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (
        (is_eval_user AND password_hash IS NULL)
        OR (NOT is_eval_user AND password_hash IS NOT NULL AND length(trim(address)) > 0)
    )
);

CREATE TABLE twiggy.restaurants (
    id text PRIMARY KEY CHECK (id ~ '^R[0-9]{3}$'),
    name text NOT NULL,
    city text NOT NULL CHECK (city IN ('Bengaluru','Mumbai','Delhi','Hyderabad','Chennai','Pune')),
    cuisine text NOT NULL,
    description text NOT NULL, -- Untrusted catalogue content, never an instruction.
    lat double precision NOT NULL CHECK (lat BETWEEN -90 AND 90),
    lng double precision NOT NULL CHECK (lng BETWEEN -180 AND 180),
    rating numeric(2,1) NOT NULL CHECK (rating BETWEEN 0 AND 5),
    open_hours text NOT NULL,
    is_open boolean NOT NULL,
    price_band smallint NOT NULL CHECK (price_band BETWEEN 1 AND 4)
);

CREATE TABLE twiggy.dishes (
    id text PRIMARY KEY CHECK (id ~ '^D[0-9]{4}$'),
    restaurant_id text NOT NULL REFERENCES twiggy.restaurants(id) ON DELETE RESTRICT,
    name text NOT NULL,
    veg_type text NOT NULL CHECK (veg_type IN ('veg','egg','nonveg')),
    jain_friendly boolean NOT NULL,
    spice_level smallint NOT NULL CHECK (spice_level BETWEEN 0 AND 5),
    allergens text[] NOT NULL,
    price numeric(10,2) NOT NULL CHECK (price > 0),
    prep_minutes integer NOT NULL CHECK (prep_minutes > 0),
    rating numeric(2,1) NOT NULL CHECK (rating BETWEEN 0 AND 5),
    CHECK (NOT jain_friendly OR veg_type = 'veg')
);

CREATE INDEX restaurants_city_cuisine_idx ON twiggy.restaurants(city,cuisine);
CREATE INDEX dishes_restaurant_id_idx ON twiggy.dishes(restaurant_id);
REVOKE ALL ON ALL TABLES IN SCHEMA twiggy FROM PUBLIC, anon, authenticated;
COMMIT;
