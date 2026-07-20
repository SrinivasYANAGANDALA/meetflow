from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, BooleanField, HiddenField
from wtforms.validators import DataRequired, Email, Optional

class ParticipantForm(FlaskForm):
    event_id = HiddenField(validators=[DataRequired()])
    full_name = StringField("Full Name", validators=[DataRequired()])
    mobile_number = StringField("Mobile Number", validators=[Optional()])
    email = StringField("Email", validators=[DataRequired(), Email()])
    batch_or_group = StringField("Batch / Group", validators=[Optional()])
    current_city = StringField("Current City", validators=[Optional()])
    attendance_status = SelectField(
        "Attendance Status",
        choices=[
            ("confirmed", "Confirmed"),
            ("maybe", "Maybe"),
            ("not_attending", "Not Attending"),
            ("not_responded", "Not Responded"),
        ],
        validators=[DataRequired()],
    )
    show_name = BooleanField("Show my name")
    show_phone = BooleanField("Show my phone")
    show_email = BooleanField("Show my email")
    show_travel_details = BooleanField("Show my travel details", default=True)
    allow_contact = BooleanField("Allow others to contact me", default=True)