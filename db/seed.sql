-- Sample data (fake people only). Dates are relative to now() so the queries always show results.
INSERT INTO customers (id, full_name, email) VALUES
 (1, 'Tendai Moyo',   'tendai@example.com'),
 (2, 'Rudo Chikafu',  'rudo@example.com'),
 (3, 'Farai Ncube',   'farai@example.com'),
 (4, 'Nyasha Dube',   'nyasha@example.com');   -- never sends a transfer (query c)

INSERT INTO recipients (id, customer_id, full_name, phone) VALUES
 (1, 1, 'Grace Moyo',      '+263771000001'),
 (2, 1, 'Tafara Moyo',     '+263771000002'),
 (3, 2, 'Blessing Chikafu','+263771000003'),
 (4, 3, 'Tinashe Ncube',   '+263771000004'),
 (5, 2, 'Chipo Sibanda',   '+263771000005');

INSERT INTO transfers (id, customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
 (1,  1, 1,  100.00,  3.00,  103.00, 'PAID',      now() - interval '20 days'),
 (2,  1, 1,   50.00,  2.00,   52.00, 'PENDING',   now() - interval '3 hours'),
 (3,  1, 2,  250.00,  7.50,  257.50, 'PAID',      now() - interval '2 days'),
 (4,  2, 3,   10.00,  2.00,   12.00, 'CANCELLED', now() - interval '5 days'),
 (5,  2, 3, 1000.00, 30.00, 1030.00, 'PAID',      now() - interval '1 day'),
 (6,  2, 5,   66.67,  2.00,   68.67, 'PENDING',   now() - interval '30 minutes'),
 (7,  3, 4,  400.00, 12.00,  412.00, 'FAILED',    now() - interval '4 days'),
 (8,  3, 4,   75.00,  2.25,   77.25, 'PAID',      now() - interval '10 days'),
 (9,  1, 2,   20.00,  2.00,   22.00, 'PENDING',   now() - interval '2 days'),
 (10, 3, 4,  500.00, 15.00,  515.00, 'PAID',      now() - interval '40 days');

-- keep identity sequences ahead of the explicit ids above
SELECT setval(pg_get_serial_sequence('customers','id'),  (SELECT max(id) FROM customers));
SELECT setval(pg_get_serial_sequence('recipients','id'), (SELECT max(id) FROM recipients));
SELECT setval(pg_get_serial_sequence('transfers','id'),  (SELECT max(id) FROM transfers));
