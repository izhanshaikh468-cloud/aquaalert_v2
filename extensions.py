# extensions.py
# Why this file exists: app.py needs the database (db) and login system
# (login_manager), and models.py ALSO needs db to define tables. If we
# created db directly inside app.py, models.py would have to import from
# app.py, and app.py would import from models.py -> a circular import
# error. Putting db and login_manager here, in their own neutral file,
# lets both app.py and models.py import them safely.

from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()
login_manager = LoginManager()
