git clone https://github.com/U-manch/django-chat.git
cd django-chat
python -m venv venv
source venv/Scripts/activate
venv/Scripts/python.exe -m pip install -r requirements.txt
venv/Scripts/python.exe manage.py migrate
venv/Scripts/python.exe manage.py runserver
