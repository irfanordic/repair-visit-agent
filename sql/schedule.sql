SELECT t.name AS technician, s.service_date, s.start_hour,
       v.id AS visit, c.name AS customer
FROM schedule s
JOIN technicians t ON t.id = s.technician_id
JOIN visits v ON v.id = s.visit_id
JOIN customers c ON c.id = v.customer_id
WHERE s.service_date = CURRENT_DATE + 1
ORDER BY t.id, s.start_hour;
