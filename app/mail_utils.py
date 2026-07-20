from flask_mail import Message
from .extensions import mail

def send_default_mail(subject, recipients, body, html=None):
    msg = Message(
        subject=subject,
        recipients=recipients,
        body=body,
        html=html
    )
    mail.send(msg)