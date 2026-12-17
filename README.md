# Django Chat

A Django web app for real-time chat: public rooms, direct messages and file sharing.

## Features

- User registration and login
- Chat rooms that any user can create, and only the creator can delete (from the app)
- Real-time messaging with typing indicators and an online users list (Django Channels)
- Unread message counts for rooms and direct messages
- Direct messages with read receipts
- File sharing in rooms (up to 10 MB per file)
- Message search across rooms
- User profiles with avatar and bio
- Staff dashboard (users, messages, rooms and activity)

## Requirements

- Python 3.10 to 3.13
- Git

## Run it locally

```bash
git clone https://github.com/U-manch/django-chat.git
cd django-chat
python -m venv venv
```

Activate the virtual environment:

| Terminal | Command |
| --- | --- |
| Git Bash (Windows) | `source venv/Scripts/activate` |
| CMD / PowerShell | `venv\Scripts\activate` |
| Linux / macOS | `source venv/bin/activate` |

Then install and start:

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## First use

The database starts empty.

1. Open http://127.0.0.1:8000/register/ and create an account, or log in at http://127.0.0.1:8000/    accounts/login/ with your superuser.
2. Create a room on the home page and join it.
3. To test live chat, register a second user in a private browser window and open the same room.
4. Log in as the superuser to see the dashboard at http://127.0.0.1:8000/dashboard/.