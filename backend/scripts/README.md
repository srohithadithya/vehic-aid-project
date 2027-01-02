# Developer scripts

One-off checks and helpers, kept out of the app code. Run them from `backend/` so Django settings resolve:

```
python -m scripts.system_validation
```

- `api_test.py`, `full_e2e_test.py`: hit a running backend over HTTP.
- `test_user.py`, `inspect_db.py`, `system_validation.py`: use the Django ORM (development settings).
