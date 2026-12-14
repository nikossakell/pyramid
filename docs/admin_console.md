# Κονσόλα ερευνητών

> Απόφαση 2026-12-13 (`docs/decisions/2026-12-13_admin_console.txt`). Endpoints: `docs/api.md`. Πίνακες:
> `docs/database.md`. UI: `docs/frontend_structure.md` (`frontend/src/admin/`).

Η κονσόλα είναι για δύο ρόλους:

| Ρόλος | Βλέπει / κάνει |
|---|---|
| `oncall` (εφημερία) | A01 Ειδοποιήσεις, A02 Λεπτομέρεια («Ανέλαβα», «Κλείσιμο», κλιμάκωση), A03 Κατάσταση συστήματος |
| `pi` (Κύριος Ερευνητής) | όλα τα παραπάνω, και A05 Αναστολές φωτογραφίας («Άρση»), A06 Ανακλήσεις, λίστα και απενεργοποίηση συμμετεχόντων (API) |

A04 δεν υπάρχει (dpia.md:65: «Τίποτα νέο»). Η εξαγωγή δεδομένων μένει **μόνο CLI**, από τον Κύριο Ερευνητή.

## 1. Είσοδος

Η ίδια οθόνη εισόδου με τα παιδιά (S02):

1. Κλειδί προσωπικού (28 χαρακτήρες Crockford, 140 bit) → αν το αίτημα έρχεται από τα `ADMIN_ALLOWED_CIDRS`, ο
   λογαριασμός είναι ενεργός και όχι κλειδωμένος: βήμα κωδικού. Αλλιώς **ακριβώς το ίδιο `401`** με ένα λάθος κλειδί.
2. Κωδικός 6 ψηφίων από εφαρμογή επαλήθευσης (TOTP, 30 s, ±1 βήμα). Κάθε βήμα χρόνου γίνεται δεκτό μία φορά. Το βήμα
   κωδικού λήγει σε 5 λεπτά. 5 λάθος κωδικοί → κλείδωμα 15 λεπτών (`STAFF_TOTP_MAX_FAILURES`, `STAFF_LOCK_MINUTES`).
3. Σύνδεση για 30 λεπτά (`ADMIN_TOKEN_TTL_MINUTES`). Προειδοποίηση 2 λεπτά πριν τη λήξη. Μετά, νέα είσοδος. Το token
   μένει μόνο στη μνήμη και στο sessionStorage της καρτέλας (όχι localStorage).

Δεν υπάρχουν κωδικοί ανάκτησης. Χαμένο κινητό → επαναφορά TOTP (§3).

## 2. Δημιουργία των δύο λογαριασμών (από άνθρωπο, όχι από το Claude Code)

Οι εντολές εκτυπώνουν **μία φορά** το κλειδί, το URI `otpauth://` και ένα QR στο τερματικό. Δεν αποθηκεύονται πουθενά
αλλού. Τρέξτε τις σε τερματικό που δεν καταγράφεται (όχι μέσα σε CI, όχι με `script`/`tee`).

Προαπαιτούμενο, μία φορά ανά εγκατάσταση: κλειδί Fernet στο `.env` (`STAFF_TOTP_KEY`). Είναι υποχρεωτικό σε production.
Αν χαθεί ή αλλάξει, κανένας λογαριασμός δεν μπαίνει μέχρι να γίνει `staff-reset-totp` σε όλους.

```bash
./venv/bin/python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# → STAFF_TOTP_KEY=... στο .env (chmod 600), μαζί με τα άλλα μυστικά
```

Λογαριασμοί. Στην παραγωγή, ορίστε ρητά το `DATABASE_URL` της παραγωγής. Χωρίς αυτό, το Makefile χρησιμοποιεί τη βάση
ανάπτυξης.

```bash
DATABASE_URL='postgresql+psycopg://…' make staff-create LABEL=pi ROLE=pi
DATABASE_URL='postgresql+psycopg://…' make staff-create LABEL=oncall ROLE=oncall
```

Για κάθε λογαριασμό:

1. Σαρώστε το QR με την εφαρμογή επαλήθευσης του κατόχου (ή περάστε το URI).
2. Πληκτρολογήστε τον πρώτο κωδικό. Ο λογαριασμός ενεργοποιείται **μόνο** όταν αυτός ο κωδικός είναι σωστός. Αλλιώς
   δεν γράφεται τίποτα στη βάση.
3. Δώστε το κλειδί στον κάτοχο, όπως δίνονται τα κλειδιά των παιδιών (όχι με email).

`LABEL`: ASCII, γράμματα/ψηφία/`-`/`_`, έως 32 χαρακτήρες. Είναι ετικέτα, **όχι όνομα**: δεν φαίνεται σε κανένα
χρονολόγιο, μόνο στην κεφαλίδα της κονσόλας του ίδιου του κατόχου.

## 3. Επαναφορά TOTP, απενεργοποίηση, λίστα

```bash
DATABASE_URL='…' make staff-reset-totp LABEL=oncall   # χαμένο κινητό: νέο μυστικό + QR, ίδιο κλειδί
DATABASE_URL='…' make staff-disable LABEL=oncall      # απενεργοποίηση (δεν διαγράφεται: το staff_id του audit μένει)
DATABASE_URL='…' make staff-list                      # label, ρόλος, ενεργός, κλειδωμένος· χωρίς μυστικά
```

Χαμένο κλειδί προσωπικού: `staff-disable` και νέος λογαριασμός με άλλο `LABEL`. Κάθε ενέργεια γράφεται στο audit
(`staff_created`, `staff_totp_reset`, `staff_disabled`) με `staff_id`.

## 4. Δίκτυο: VPN του ΑΠΘ

Δύο επίπεδα, και τα δύο υποχρεωτικά:

1. **Nginx** (`nginx/sites-available/pyramid.conf`): `allow/deny` στα `/api/v1/admin/` και `/api/v1/auth/staff/`.
   **Πριν την εγκατάσταση, το `allow 10.0.0.0/8` πρέπει να στενέψει στα ranges του VPN του ΑΠΘ.**
2. **Backend**: `ADMIN_ALLOWED_CIDRS` στο `.env`, ίδια ranges με τον Nginx. Ελέγχεται στο βήμα του κλειδιού, στο βήμα του
   κωδικού και σε κάθε `/admin/*` αίτημα (`403 forbidden` από άλλο δίκτυο). Προεπιλογή: `127.0.0.1/32,::1/128`
   (μόνο τοπικά).

Η IP του client έρχεται από το `X-Forwarded-For`. Ο Nginx το **αντικαθιστά** (`$remote_addr`). Το uvicorn το
εμπιστεύεται μόνο από το `FORWARDED_ALLOW_IPS` (το subnet του compose, `docker-compose.prod.yml`). Κανένα άλλο
`X-Forwarded-For` δεν λαμβάνεται υπόψη.

## 5. Email ειδοποιήσεων

Κάθε νέο alert μπαίνει σε outbox (`alert_notifications`). Η εργασία `python -m app.jobs.alert_notifications`:

- στέλνει όσα email εκκρεμούν·
- προσθέτει υπενθύμιση όσο ένα alert μένει «Νέα» για `ALERT_REMIND_HOURS` (4, [*SOP])·
- προσθέτει ημερήσια σύνοψη (πλήθος ανοιχτών) από τις `ALERT_SUMMARY_HOUR` (8, [*SOP])·
- γράφει κάθε εκτέλεση στο `job_runs` (`failed` αν απέτυχε αποστολή). Το A03 δείχνει εκκρεμή, σε επανάληψη και
  αποτυχημένα (μετά από `ALERT_EMAIL_MAX_ATTEMPTS`).

Κείμενο [*προς έγκριση]. Θέμα «PYRAMID: νέα ειδοποίηση». Σώμα «Υπάρχει νέα ειδοποίηση προτεραιότητας {high|medium}.
Συνδεθείτε στην κονσόλα.» **Ποτέ** κωδικός, κατηγορία, id ή σύνδεσμος.

Ρυθμίσεις (`.env`):

```bash
ALERT_EMAIL_ENABLED=true
ALERT_EMAIL_TO=oncall@…,pi@…          # λίστα με κόμμα· μόνο εδώ, ποτέ στη βάση
SMTP_HOST=smtp.auth.gr                # [να επιβεβαιωθεί με το Κέντρο Ηλεκτρονικής Διακυβέρνησης]
SMTP_PORT=587
SMTP_USER=…
SMTP_PASSWORD=…
SMTP_FROM=…
```

Το STARTTLS είναι υποχρεωτικό, με έλεγχο πιστοποιητικού. Server χωρίς STARTTLS = αποτυχία, ποτέ αποστολή σε απλό
κείμενο. Με `ALERT_EMAIL_ENABLED=true` και κενό `ALERT_EMAIL_TO`, `SMTP_HOST` ή `SMTP_FROM`, η εφαρμογή δεν ξεκινά.

Χρονοπρογραμματισμός κάθε 5 λεπτά, με systemd timer στον host (ή αντίστοιχη γραμμή cron):

```ini
# /etc/systemd/system/pyramid-alert-email.service
[Service]
Type=oneshot
WorkingDirectory=/opt/pyramid
ExecStart=/usr/bin/docker compose -f docker-compose.prod.yml exec -T backend python -m app.jobs.alert_notifications

# /etc/systemd/system/pyramid-alert-email.timer
[Timer]
OnCalendar=*:0/5
Persistent=true
[Install]
WantedBy=timers.target
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now pyramid-alert-email.timer
# cron, εναλλακτικά: */5 * * * * cd /opt/pyramid && docker compose -f docker-compose.prod.yml exec -T backend python -m app.jobs.alert_notifications
```

## 6. Αυτόματα alerts κινδύνου

`RISK_AUTO_ALERTS_ENABLED=false` μέχρι ο παιδίατρος να εγκρίνει το λεξικό `data/risk_lexicon.json` (κατηγορίες [*SOP]).
Όταν ενεργοποιηθεί, ο ίδιος έλεγχος τρέχει στο `/ask` και στο `/meals/text`. Η απάντηση προς το παιδί δεν αλλάζει.

- **high** (κατηγορίες `support`): alert με την πρώτη εμφάνιση. Κρατά αμέσως την ανατροφοδότηση πρόσληψης.
- **medium** (μόνο το ρητό υποσύνολο `weight_control`, ποτέ οι κοινές λέξεις δίαιτας): alert μετά από
  `RISK_MEDIUM_THRESHOLD` (3) σήματα σε `RISK_MEDIUM_WINDOW_DAYS` (7) ημέρες ([*παιδίατρος]). **Δεν** κρατά την
  ανατροφοδότηση, εκτός αν κάποιος πατήσει «Κλιμάκωση» στο A02.
- Όσο ένα alert του ίδιου κωδικού και κατηγορίας είναι ανοιχτό, κάθε νέο σήμα είναι γεγονός «Νέο σήμα» με πλήθος, όχι νέο
  alert.

## 7. Τι δείχνει και τι δεν δείχνει η κονσόλα

| Δείχνει | Δεν δείχνει ποτέ |
|---|---|
| Κωδικό συμμετέχοντα (ψευδώνυμο) | Ονόματα (η αντιστοίχιση ονόματος ↔ κωδικού μένει εκτός συστήματος, στον Κύριο Ερευνητή) |
| Κατηγορία, προτεραιότητα, πηγή, κατάσταση alert | Κείμενο του παιδιού (Βοηθός, «Γράψε τι έφαγες»), ελεύθερο κείμενο |
| Χρονολόγιο με **ρόλο** (pi / oncall / system) | Label ή staff_id στο χρονολόγιο (μόνο στο audit, για λογοδοσία) |
| Μία σημείωση ανά alert (του προσωπικού) | Σημείωση ανά γεγονός |
| Αναστολές: κωδικό, έως πότε, πλήθος απορρίψεων | Έξοδο μοντέλων (`photo_processed`, `text_processed`, `suggestion_outcome`) |
| Ανακλήσεις: κωδικό, ημερομηνία | Απορρίψεις και screening (`photo_rejected`, `screening_rejected`) |
| Κατάσταση συστήματος: εκδόσεις, υπηρεσίες, εργασίες, πλήθη του outbox | Τι έφαγε ένα παιδί (γεύματα, τρόφιμα), εικόνες |

Αναφορές στη DPIA: dpia.md:61 (`alert_events`, χρονολόγιο μέσω κονσόλας), dpia.md:63–64 (έξοδος μοντέλου και
`suggestion_outcome`: «Κανένα endpoint, ούτε η κονσόλα»), dpia.md:65 (`GET /admin/participants`,
«Τίποτα νέο»· γι' αυτό δεν υπάρχει A04). Το allow-list του audit (`app/core/audit.py`,
`docs/database.md` «Who reads `audit_log`») επιβάλλει τα παραπάνω σε tests.

### Κείμενο της DPIA προς ενημέρωση στην επόμενη αναθεώρηση

Η `docs/dpia.md` **δεν** αλλάχτηκε. Στην επόμενη αναθεώρηση:

- dpia.md:61 και dpia.md:65 αναφέρουν `X-Admin-Token`. Αντικαταστάθηκε από ατομικούς λογαριασμούς προσωπικού με
  υποχρεωτικό TOTP (§1–§3) και έλεγχο δικτύου σε δύο επίπεδα (§4).
- Νέα επεξεργασία: αυτόματα alerts κινδύνου (`risk_signal` στο audit με κωδικό + κατηγορία + σοβαρότητα + πηγή,
  `alerts.severity/source`), email ειδοποιήσεων (μόνο προτεραιότητα, χωρίς κωδικό), πίνακας `staff`.
