# CEN3031-Project

## To Run Locally

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe app.py
```

## To Run Tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests
```

## Making an Account

Usernames must be unique and are case-insensitive. Passwords must be at least 6 characters long.

All new accounts have the member role by default.