# Consent withdrawal = account deletion

Decision 2026-12-13 (`docs/decisions/2026-12-13_withdrawal_and_audit.txt`). A participant can withdraw consent from
the app; this deletes the account and the study data. Withdrawal through the research team stays possible
(`POST /admin/participants/{id}/deactivate` only deactivates; data are kept).

## Flow

1. Profile → «Ρυθμίσεις» → «Ανάκληση συγκατάθεσης και διαγραφή λογαριασμού» (`WithdrawDialog`).
2. Step 1: «Είστε σίγουρος/η;» (irreversible, all app data deleted, the research team is the alternative); «Όχι» has
   the focus.
3. Step 2: the child types the access key again. Online only.
4. `POST /api/v1/me/withdraw {access_key}` with the child's JWT. The key's HMAC must equal the participant's
   `key_hmac` (same code as login). Wrong key: `403 {"detail": "key_mismatch"}`, counted in the login failure limit
   per IP (`LOGIN_MAX_FAILURES` / `LOGIN_WINDOW_MINUTES`, then `429` for withdraw and login).
5. `204`: the app removes every `pyramid.*` key from localStorage (token, offline queue, cache, preferences, flags)
   and shows `/withdrawn` («Η συμμετοχή σου σταμάτησε…»), with no way back into the app.

## What is deleted (one transaction, `app/services/withdrawal_service.py`)

1. `audit_log` gets `consent_withdrawn` (participant_id, ts; empty payload).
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
  `withdraw_key_mismatch`, `consent_withdrawn`. No free text, image or key in any of them.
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
