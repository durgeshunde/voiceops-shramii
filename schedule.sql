SELECT t.name AS technician, d.service_day,
       (ARRAY['09:00','11:00','14:00','16:00'])[s.slot+1] AS starts,
       c.name AS customer, c.appliance, v.status
FROM schedule s
JOIN shifts d ON d.id=s.shift
JOIN visits v USING (shift, customer)
JOIN customers c ON c.id=s.customer
JOIN technicians t ON t.id=s.tech
WHERE s.shift=%s AND d.service_day=(now() AT TIME ZONE 'Asia/Kolkata')::date + 1
ORDER BY t.id, s.slot;
