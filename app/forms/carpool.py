from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField, DateField, TimeField, TextAreaField, HiddenField, SelectField
from wtforms.validators import DataRequired, NumberRange, Optional

class CarpoolForm(FlaskForm):
    event_id = HiddenField(validators=[DataRequired()])
    title = StringField("Title", validators=[DataRequired()])
    origin_city = StringField("Origin City", validators=[DataRequired()])
    origin_area = StringField("Origin Area", validators=[Optional()])
    driver_participant_id = HiddenField(validators=[Optional()])
    vehicle_type = StringField("Vehicle Type", validators=[Optional()])
    departure_date = DateField(validators=[DataRequired()], format="%Y-%m-%d")
    departure_time = TimeField(validators=[DataRequired()], format="%H:%M")
    seats_available = IntegerField(validators=[DataRequired(), NumberRange(min=1, max=20)])
    pickup_notes = TextAreaField(validators=[Optional()])
    contact_preference = StringField(validators=[Optional()])
    status = SelectField(
        choices=[("open", "Open"), ("full", "Full"), ("cancelled", "Cancelled"), ("completed", "Completed")],
        default="open"
    )