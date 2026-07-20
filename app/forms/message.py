from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SelectField, HiddenField, BooleanField
from wtforms.validators import DataRequired, Optional

class MessageForm(FlaskForm):
    event_id = HiddenField(validators=[DataRequired()])
    posted_by = HiddenField(validators=[DataRequired()])
    title = StringField(validators=[Optional()])
    message_text = TextAreaField(validators=[DataRequired()])
    category = SelectField(
        choices=[
            ("general", "General"),
            ("travel", "Travel"),
            ("carpool", "Carpool"),
            ("question", "Question"),
            ("announcement", "Announcement"),
            ("urgent", "Urgent"),
            ("lostfound", "Lost & Found"),
            ("photos", "Photos"),
            ("memories", "Memories"),
        ],
        validators=[DataRequired()],
    )
    visibility_type = SelectField(
        choices=[("everyone", "Everyone"), ("city", "City"), ("carpoolgroup", "Carpool Group")],
        default="everyone"
    )
    target_city = StringField(validators=[Optional()])
    target_carpool_group_id = HiddenField(validators=[Optional()])
    is_pinned = BooleanField(default=False)