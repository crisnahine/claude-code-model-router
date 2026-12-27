-- People type their address with a capital and can't sign in. One account per address, whatever the case.

-- migrate:up
UPDATE users SET email = trim(email) WHERE email <> trim(email);
ALTER TABLE users DROP CONSTRAINT users_email_key;
CREATE UNIQUE INDEX users_email_lower_key ON users (lower(email));

-- migrate:down
DROP INDEX users_email_lower_key;
ALTER TABLE users ADD CONSTRAINT users_email_key UNIQUE (email);
