-- Siskin Access joins with its own customers and its own account numbers. Some of them we have as well.

-- migrate:up
ALTER TABLE customers ADD COLUMN company_code text;
UPDATE customers SET company_code = 'DUN';
ALTER TABLE customers ALTER COLUMN company_code SET NOT NULL;
ALTER TABLE customers DROP CONSTRAINT customers_account_no_key;
ALTER TABLE customers ADD CONSTRAINT customers_account_key UNIQUE (company_code, account_no);

-- migrate:down
ALTER TABLE customers DROP CONSTRAINT customers_account_key;
ALTER TABLE customers ADD CONSTRAINT customers_account_no_key UNIQUE (account_no);
ALTER TABLE customers DROP COLUMN company_code;
