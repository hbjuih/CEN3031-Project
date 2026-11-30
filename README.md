# CEN3031-Project

## To Run Locally

1. Download the ZIP
2. Extract it
3. Open a terminal and navigate to the extracted file
4. Install the requirements
5. Start the app
6. Open and browser and go to: http://127.0.0.1:5000/

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe app.py
```

## If Above Didn't Work, Try This Instead

```powershell
python -m install -r backend/requirements.txt
python app.py
```

## Making an Account

Usernames must be unique and are case-insensitive. Passwords must be at least 6 characters long.

All new accounts have the member role by default.