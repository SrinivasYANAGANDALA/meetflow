from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, IntegerField, DateField, TimeField, TextAreaField, HiddenField
from wtforms.validators import DataRequired, Optional, NumberRange

class TravelForm(FlaskForm):
    event_id = HiddenField(validators=[DataRequired()])
    participant_id = HiddenField(validators=[DataRequired()])
    origin_city = StringField("Origin City", validators=[DataRequired()])
    origin_area = StringField("Origin Area", validators=[Optional()])
    google_maps_link = StringField("Google Maps Link", validators=[Optional()])
    travel_mode = SelectField(
        "Travel Mode",
        choices=[
            ("own_car", "Own Car"),
            ("need_carpool", "Need Carpool"),
            ("train", "Train"),
            ("bus", "Bus"),
            ("flight", "Flight"),
            ("taxi", "Taxi"),
            ("not_decided", "Not Decided"),
        ],
        validators=[DataRequired()],
    )
    departure_date = DateField(validators=[Optional()], format="%Y-%m-%d")
    departure_time = TimeField(validators=[Optional()], format="%H:%M")
    expected_arrival_date = DateField(validators=[Optional()], format="%Y-%m-%d")
    expected_arrival_time = TimeField(validators=[Optional()], format="%H:%M")
    return_date = DateField(validators=[Optional()], format="%Y-%m-%d")
    return_time = TimeField(validators=[Optional()], format="%H:%M")
    people_count = IntegerField(validators=[Optional(), NumberRange(min=1)])
    luggage_count = IntegerField(validators=[Optional(), NumberRange(min=0)])
    travel_note = TextAreaField(validators=[Optional()])