CREATE TABLE app.learners (
  owner_id text PRIMARY KEY,
  data text NOT NULL,
  write_version integer NOT NULL DEFAULT 0,
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE app.commands (
  owner_id text NOT NULL,
  id uuid NOT NULL,
  payload text NOT NULL,
  status text NOT NULL,
  result text,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (owner_id, id)
);
CREATE TABLE app.rewards (
  owner_id text NOT NULL,
  chapter text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (owner_id, chapter)
);
