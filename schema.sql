CREATE TABLE IF NOT EXISTS shifts (
  id uuid PRIMARY KEY, service_day date NOT NULL, created_at timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS customers (
  id int PRIMARY KEY, name text NOT NULL, appliance text NOT NULL
);
CREATE TABLE IF NOT EXISTS technicians (id int PRIMARY KEY, name text NOT NULL);
CREATE TABLE IF NOT EXISTS visits (
  shift uuid REFERENCES shifts, customer int REFERENCES customers, original int NOT NULL,
  status text NOT NULL, reason text NOT NULL, do_not_call boolean DEFAULT false,
  PRIMARY KEY (shift,customer)
);
CREATE TABLE IF NOT EXISTS schedule (
  shift uuid, customer int, tech int REFERENCES technicians, slot int CHECK(slot BETWEEN 0 AND 3),
  PRIMARY KEY (shift,tech,slot), UNIQUE(shift,customer),
  FOREIGN KEY (shift,customer) REFERENCES visits
);
CREATE TABLE IF NOT EXISTS waiting (
  shift uuid REFERENCES shifts, customer int REFERENCES customers, PRIMARY KEY (shift,customer)
);
CREATE TABLE IF NOT EXISTS responses (
  event uuid PRIMARY KEY, shift uuid, customer int, keypad text, outcome text NOT NULL,
  created_at timestamptz DEFAULT clock_timestamp(), payload jsonb NOT NULL, synced boolean DEFAULT false,
  FOREIGN KEY (shift,customer) REFERENCES visits
);
CREATE INDEX IF NOT EXISTS pending_events ON responses(created_at) WHERE NOT synced;
