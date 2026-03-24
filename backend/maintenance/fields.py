import json

from django.db import models


class JsonTextField(models.TextField):
    def __init__(self, *args, **kwargs):
        self.default_value = kwargs.get('default', None)
        super().__init__(*args, **kwargs)

    def to_python(self, value):
        if value is None:
            return None
        if isinstance(value, (dict, list)):
            return value
        if isinstance(value, str):
            if value == '':
                return self.default_value() if callable(self.default_value) else self.default_value
            try:
                return json.loads(value)
            except Exception:
                return self.default_value() if callable(self.default_value) else self.default_value
        return value

    def from_db_value(self, value, expression, connection):
        return self.to_python(value)

    def get_prep_value(self, value):
        if value is None:
            return None
        if isinstance(value, str):
            return value
        try:
            return json.dumps(value, ensure_ascii=False, separators=(',', ':'))
        except Exception:
            return json.dumps(self.default_value() if callable(self.default_value) else self.default_value, ensure_ascii=False)

