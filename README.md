git clone https://github.com/U-manch/django-chat.git
cd django-chat
python -m venv venv
source venv/Scripts/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver