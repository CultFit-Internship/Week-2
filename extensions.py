from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager

# Shared extension instances, initialized in app.py via init_app()
db = SQLAlchemy()
bcrypt = Bcrypt()
jwt = JWTManager()
