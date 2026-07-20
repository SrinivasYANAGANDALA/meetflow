from flask_wtf import CSRFProtect
from flask_mail import Mail

mail = Mail()
csrf = CSRFProtect()