# Consent withdrawal = account deletion

Decision 2026-12-13 (`docs/decisions/2026-12-13_withdrawal_and_audit.txt`), changed on 2026-12-22
(`docs/decisions/2026-12-22_withdrawal_console_sources_166.txt`): **only the Principal Investigator withdraws a
participant, by hand, from the researcher console.** The child's app has no withdrawal button, dialog or endpoint any
more. Withdrawal deletes the account and the study data. (`POST /admin/participants/{id}/deactivate` still exists: it
only deactivates and keeps the data.)

## Flow

1. The child or the parent asks the research team (M10 «Πώς σταματάω τη συμμετοχή» says the team deletes the account;
   the app cannot).
2. Console → «Ανακλήσεις» (A06, role `pi`) → «Χειροκίνητη ανάκληση και διαγραφή»: the participant code (suggested from
   `GET /admin/participants`), a tick that the request exists and the code is the right child's, then a final browser
   confirmation that repeats the code.
3. `POST /api/v1/admin/participants/{id}/withdraw` with the console token. `200 {participant_id, withdrawn_at}`;
   unknown code `404 not_found`; already withdrawn `409 already_withdrawn` (after a restore, use
   `make apply-withdrawals`, below); role `oncall` `403`.
4. The console reminds the PI to destroy the name ↔ code mapping and the forms. The child's next request returns
   `401` (session expired, M09) and the key no longer logs in.

## What is deleted (one transaction, `app/services/withdrawal_service.py`)

1. `audit_log` gets `consent_withdrawn` (participant_id, ts; payload `{staff_id}` only, for accountability).
2. `withdrawals` gets (participant_id, withdrawn_at). No other columns, no foreign key.
3. Hard delete of the participant's rows in `meal_items` (soft-deleted ones too), `meals`, `day_status`,
   `feedback_records`, `card_drops`, `help_messages` (the child's messages to the team, decision 2026-12-14), and the
   `participants` row.
4. `alerts.participant_id` is set to NULL (migration 007): the safety record and its append-only `alert_events`
   timeline stay, unlinked from the participant in that table.

Afterwards every token of the participant returns `401` (the row is gone), and the old key at login returns the same
`401` as any unknown key.

## What stays

- `audit_log`: append-only (triggers), so earlier rows keep the pseudonym, which no longer matches a participant.
  Events with participant-linked content (pseudonym plus payload): `participant_created` (arm),
  `login_*`, `avatar_changed`, `meal_confirmed` / `meal_confirm_repeated` / `meal_deleted` / `meal_item_deleted`
  (meal ids, slots, dates, food_ids), `day_completed` / `day_reopened`, `suggestion_outcome` (food_ids; links the
  unlinked `photo_processed` / `text_processed` rows through `analysis_id`), `photo_rejected`, `photo_suspended`,
  `feedback_presented` / `feedback_generation` / `feedback_unavailable` (message keys, rule ids, text hashes),
  `cards_dropped` / `card_opened`, `ask` (question length, retrieved chunk ids), `alert_created` /
  `alert_status_changed` (**alert_id**: links the unlinked alert back to the pseudonym), `participant_deactivated`,
  `withdraw_key_mismatch` (only rows from before 2026-12-22), `consent_withdrawn`. No free text, image or key in any of them.
- `alerts` (unlinked) and `alert_events`.
- `withdrawals` (pseudonym and time).
- On paper / with the Principal Investigator: the name ↔ code mapping and the forms. `GET /admin/withdrawals` lists
  the pseudonyms to destroy them; once destroyed, nothing left links the pseudonym to a child.

## Database restore

A backup taken before a withdrawal still holds that child's data. **After every restore** (backups, decision 6):

```
make migrate
DATABASE_URL=... make apply-withdrawals            # scripts/apply_withdrawals.py
```

It repeats step 3–4 for every id in `withdrawals` and is idempotent (a second run deletes nothing). If the backup is
older than some `withdrawals` rows too, pass the list the Principal Investigator keeps (an export of
`GET /admin/withdrawals`, one `participant_id[,withdrawn_at]` per line):

```
DATABASE_URL=... make apply-withdrawals IDS_FILE=withdrawals.csv
```

Missing ids are added to `withdrawals` first. The script never touches `audit_log`.
